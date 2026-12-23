"""How many tokens do a page, a photograph, a screenshot and an interview take?

The script counts images with the rule that Anthropic publishes and first checks itself against the
examples on Anthropic's own pages. Then it prices a few things from the post: one A4 page at three
resolutions, a large photograph of a herbarium sheet, the screenshots of an agent, a filing of 50
pages sent in four ways, and half an hour of speech.

In the output, look at the last two rows of the A4 page. On the standard tier they cost the same,
because both scans are shrunk to the same size before the model sees them. On the high-resolution
tier, that happens only to the larger one.

Published numbers, consulted 23 December 2026:
  Anthropic, "Vision": one visual token per patch of 28 x 28 pixels, two tiers of limits, and the
    example sizes in VISION_TABLE. Claude 4.7 and later models are on the high-resolution tier.
  Anthropic, "Coordinates and bounding boxes": how an image that is too large is shrunk, with an A4
    page of 1075 x 1520 pixels as the example.
  Anthropic, "PDF support": in a PDF document block, a page image takes at most 1568 tokens on every model.
  Anthropic, "Pricing": the input prices. Google, "Audio understanding": 32 tokens per second.
Every page count, word count, session length and call length below is invented. No model is called.
"""
import math

PATCH = 28                                             # pixels per side of one visual token
TIERS = {"standard": (1568, 1568), "high-res": (2576, 4784)}   # (longest edge in pixels, most visual tokens)


def visual_tokens(width, height):
    """One visual token per 28 x 28 patch, rounding each side up."""
    return math.ceil(width / PATCH) * math.ceil(height / PATCH)


def fits(width, height, max_edge, max_tokens):
    """Both limits have to hold. An image can pass the edge limit and still fail on its tokens."""
    return (math.ceil(width / PATCH) * PATCH <= max_edge
            and math.ceil(height / PATCH) * PATCH <= max_edge
            and visual_tokens(width, height) <= max_tokens)


def resized(width, height, tier="high-res"):
    """The size an image is downscaled to before it is read: unchanged if it fits both limits."""
    max_edge, max_tokens = TIERS[tier]
    if fits(width, height, max_edge, max_tokens):
        return width, height
    if height > width:
        h, w = resized(height, width, tier)
        return w, h
    aspect = width / height
    lo, hi = 1, width                  # binary search on the long edge: lo always fits, hi never does
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if fits(mid, max(round(mid / aspect), 1), max_edge, max_tokens):
            lo = mid
        else:
            hi = mid
    return lo, max(round(lo / aspect), 1)


def image_tokens(width, height, tier="high-res"):
    return visual_tokens(*resized(width, height, tier))


def a4(dpi):
    """Pixel size of an A4 page (210 x 297 mm) rendered at a given resolution."""
    return round(210 / 25.4 * dpi), round(297 / 25.4 * dpi)


# The "Vision" page's table: (width, height) -> (standard-tier tokens, high-resolution-tier tokens)
VISION_TABLE = {(200, 200): (64, 64), (1000, 1000): (1296, 1296), (1092, 1092): (1521, 1521),
                (1920, 1080): (1560, 2691), (2000, 1500): (1564, 3888), (3840, 2160): (1560, 4784)}
for (w, h), tokens in VISION_TABLE.items():
    assert (image_tokens(w, h, "standard"), image_tokens(w, h)) == tokens, (w, h)
assert resized(1075, 1520, "standard") == (924, 1307)
print(f"rule check: the {len(VISION_TABLE)} sizes of the Vision page and its A4 example reproduce")

print("\none A4 page sent as an image")
for dpi in (72, 130, 300):
    w, h = a4(dpi)
    cells = []
    for tier in TIERS:
        rw, rh = resized(w, h, tier)
        cells.append(f"{tier} {rw}x{rh} = {visual_tokens(rw, rh)} tokens")
    print(f"  {dpi:3d} dpi, {w}x{h}: " + "; ".join(cells))

PAGE = image_tokens(*a4(130))
OPUS, HAIKU, HAIKU_LONG = 4.0, 0.10, 0.50   # dollars per million input tokens; Haiku 5.5 above 100,000 tokens
print(f"1000 pages at 130 dpi on Claude Opus 5.6: {1000 * PAGE} tokens, "
      f"{1000 * PAGE * OPUS / 1e6:.2f} dollars of input")

SHEET, NOTE = (4600, 6600), (1000, 400)     # a photographed herbarium sheet, and the pencil note cut out of it
seen = resized(*SHEET)
print(f"\nherbarium sheet {SHEET[0]}x{SHEET[1]}: read at {seen[0]}x{seen[1]}, {image_tokens(*SHEET)} tokens; "
      f"the note alone, {NOTE[0]}x{NOTE[1]}: {image_tokens(*NOTE)} tokens")

SHOT, TURNS, KEEP = (1280, 800), 20, 3
per_shot = image_tokens(*SHOT)
print(f"screenshot {SHOT[0]}x{SHOT[1]}: {per_shot} tokens; after {TURNS} turns, "
      f"all kept {TURNS * per_shot}, last {KEEP} kept {KEEP * per_shot}")

WORDS_PER_TOKEN = 0.55                 # English prose on current Claude models, from post 04
WORDS_PER_PAGE = 550                   # a full page of prose
TEXT_PAGE = round(WORDS_PER_PAGE / WORDS_PER_TOKEN)
PDF_IMAGE = 1568                       # the most that a page image takes inside a PDF document block


def route(page):
    """Pixels when there is no text layer or the layout carries meaning; extracted text otherwise."""
    return "pixels" if not page["text_layer"] or page["layout_matters"] else "text"


def haiku_cost(tokens):
    """Above 100,000 prompt tokens, the whole request pays the higher price."""
    return tokens * (HAIKU_LONG if tokens > 100_000 else HAIKU) / 1e6


FILING = [{"kind": "prose", "text_layer": True, "layout_matters": False}] * 40 \
    + [{"kind": "table", "text_layer": True, "layout_matters": True}] * 10
cost = {"text": TEXT_PAGE, "pixels": PAGE}
ways = {"all text": len(FILING) * TEXT_PAGE,
        "routed per page": sum(cost[route(p)] for p in FILING),
        "all pixels": len(FILING) * PAGE,
        "PDF block, at most": len(FILING) * (TEXT_PAGE + PDF_IMAGE)}
print(f"\npage as text {TEXT_PAGE} tokens, as pixels {PAGE} tokens")
print("50-page filing (40 prose, 10 tables), input on Claude Haiku 5.5")
for way, tokens in ways.items():
    print(f"  {way:18s} {tokens:7d} tokens  {haiku_cost(tokens):.4f} dollars")
print(f"scanned invoice, no text layer: {route({'text_layer': False, 'layout_matters': False})}")

MINUTES, AUDIO_PER_SECOND, WORDS_PER_MINUTE = 30, 32, 150
words = MINUTES * WORDS_PER_MINUTE
print(f"\n{MINUTES}-minute interview: native audio {MINUTES * 60 * AUDIO_PER_SECOND} tokens; transcript of {words} words: "
      f"{round(words / 0.75)} tokens at 0.75 words a token, {round(words / WORDS_PER_TOKEN)} at {WORDS_PER_TOKEN}")
