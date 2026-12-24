"""What does a trace of one agent turn look like, and what can we compute from it?

A small tracer records nested spans, one for each step of a support agent's turn, and keeps them in a trace
store. The turn stops after its first tool call. In the output, look first at the tree: one span takes most
of the time and nearly all of the money. Then compare the two cache-hit rates under it. Both divide the same
cache reads, and only one uses the right total.

The turn is simulated with a fake clock and invented token counts, so no model is called and every run
prints the same numbers. The attribute names that start with "gen_ai." follow the OpenTelemetry semantic
conventions for generative AI (status: Development, consulted 23 December 2026). The names follow them, and the
stored texts keep Anthropic's own shape. "cost_usd" is our own name.
"""
import copy
import json
import time
from contextlib import contextmanager

# Dollars per million tokens, and the price of a cache read as a fraction of the input price, from
# Anthropic's "Pricing" page, consulted 23 December 2026. The Haiku rates hold for prompts of up to
# 100,000 tokens. Longer prompts cost five times as much, which this small table leaves out.
RATES = {
    "claude-opus-5-6": {"input": 4.00, "output": 20.00, "cache_read": 0.05},
    "claude-sonnet-5-6": {"input": 2.00, "output": 10.00, "cache_read": 0.05},
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50, "cache_read": 0.1},
}
CACHE_WRITE_5M = 1.25  # a write that lives five minutes, as a multiple of the input price


class Clock:
    """A fake clock in milliseconds, so that every run prints the same times."""

    def __init__(self):
        self.now = 0

    def advance(self, ms):
        self.now += ms


class RealClock:
    """The clock for live calls, in milliseconds. It never runs backwards."""

    @property
    def now(self):
        return round(time.monotonic() * 1000)


class Tracer:
    """Records nested spans. When the outermost span ends, the trace goes into the store."""

    def __init__(self, clock):
        self.clock = clock
        self.stack = []
        self.store = []  # the trace store: one record per finished trace

    @contextmanager
    def span(self, name, **attrs):
        record = {"name": name, "start_ms": self.clock.now, "attrs": dict(attrs), "children": []}
        if self.stack:
            self.stack[-1]["children"].append(record)
        self.stack.append(record)
        try:
            yield record
        except Exception as error:
            record["attrs"]["error.type"] = type(error).__name__  # a timeout, for example
            raise
        finally:
            record["end_ms"] = self.clock.now
            self.stack.pop()
            if not self.stack:
                self.store.append(record)


# usage holds Anthropic's fields. Its input_tokens counts only the tokens after the last cache breakpoint, so the
# total input is the sum of three fields. Thinking tokens are part of output_tokens, so they are recorded but not
# billed again. Every cache write is priced as a five-minute one.
def record_usage(span, model, usage):
    """Copy a provider usage block onto an LLM span, and price the call."""
    fresh = usage["input_tokens"]
    read = usage.get("cache_read_input_tokens", 0)
    write = usage.get("cache_creation_input_tokens", 0)
    out = usage["output_tokens"]
    rate = RATES[model]
    a = span["attrs"]
    a["gen_ai.request.model"] = model
    a["gen_ai.usage.input_tokens"] = fresh + read + write
    a["gen_ai.usage.cache_read.input_tokens"] = read
    a["gen_ai.usage.cache_write.input_tokens"] = write
    a["gen_ai.usage.output_tokens"] = out
    a["gen_ai.usage.reasoning.output_tokens"] = usage.get("thinking_tokens", 0)
    a["cost_usd"] = (
        fresh * rate["input"]
        + write * rate["input"] * CACHE_WRITE_5M
        + read * rate["input"] * rate["cache_read"]
        + out * rate["output"]
    ) / 1e6


def traced_anthropic_call(tracer, model, system, messages, tools=None, max_tokens=4096):
    """The live version: one Messages API call inside a span. Needs the anthropic SDK and a key.

    Give the tracer a RealClock, or every call seems to take no time. max_tokens leaves room for thinking, which
    counts towards it and is always on for Claude Sonnet 5.6. The SDK's own retries are off, because they would
    hide inside one span: the caller retries, and each attempt gets a span.
    """
    if model not in RATES:
        raise ValueError(f"no price for {model}")  # before the call, and not after you have paid for it
    from anthropic import Anthropic  # imported here so that the offline run needs no SDK

    request = {"model": model, "max_tokens": max_tokens, "system": system, "messages": messages}
    if tools:
        request["tools"] = tools
    with tracer.span("llm_call") as s:
        a = s["attrs"]
        # Content capture: a decision, not a default. It stands before the call, so that a call that fails
        # still leaves its prompt. The copies matter, because an agent loop goes on appending to the list.
        a["gen_ai.system_instructions"] = copy.deepcopy(system)
        a["gen_ai.input.messages"] = copy.deepcopy(messages)
        a["gen_ai.tool.definitions"] = copy.deepcopy(tools or [])
        resp = Anthropic(max_retries=0).messages.create(**request)
        u = resp.usage
        details = getattr(u, "output_tokens_details", None)
        record_usage(s, model, {
            "input_tokens": u.input_tokens,
            "cache_read_input_tokens": u.cache_read_input_tokens or 0,
            "cache_creation_input_tokens": u.cache_creation_input_tokens or 0,
            "output_tokens": u.output_tokens,
            "thinking_tokens": details.thinking_tokens if details else 0,
        })
        a["gen_ai.response.finish_reasons"] = [resp.stop_reason]
        a["gen_ai.output.messages"] = [block.model_dump() for block in resp.content]
        return resp


# The simulated turn: span name -> milliseconds of its own work (illustrative).
WORK_MS = {
    "load_memory": 30, "select_tools": 10, "query_rewrite": 350, "hybrid_search": 90,
    "rerank": 120, "llm_call": 3800, "issue_refund": 40, "db_query": 60,
}
REWRITE_USAGE = {"input_tokens": 300, "output_tokens": 40}
MAIN_USAGE = {"input_tokens": 5900, "cache_read_input_tokens": 4600,
              "cache_creation_input_tokens": 0, "output_tokens": 400, "thinking_tokens": 150}


def simulate_turn(tracer, clock):
    """The start of one support-agent turn: context, retrieval, a model call and the refund it asks for."""
    work = lambda name: clock.advance(WORK_MS[name])  # noqa: E731
    with tracer.span("turn", session_id="session-A1B2", turn=7, release="r42"):
        with tracer.span("assemble_context"):
            with tracer.span("load_memory", rows=3):
                work("load_memory")
            with tracer.span("select_tools", tools=4):
                work("select_tools")
        with tracer.span("retrieve"):
            with tracer.span("query_rewrite") as s:
                work("query_rewrite")
                record_usage(s, "claude-haiku-5-5", REWRITE_USAGE)
            with tracer.span("hybrid_search", top_n=50):
                work("hybrid_search")
            with tracer.span("rerank", top_k=5):
                work("rerank")
        with tracer.span("llm_call") as s:
            work("llm_call")
            record_usage(s, "claude-sonnet-5-6", MAIN_USAGE)
            s["attrs"]["gen_ai.response.finish_reasons"] = ["tool_use"]
            s["attrs"]["gen_ai.input.messages"] = "[the full prompt: layers 01 to 06]"
            s["attrs"]["gen_ai.output.messages"] = "[the full response]"
        with tracer.span("tool_call", tool="issue_refund"):
            work("issue_refund")
            with tracer.span("db_query"):
                work("db_query")


def walk(record, depth=0):
    """Yield every span of a trace with its depth, parents before children."""
    yield depth, record
    for child in record["children"]:
        yield from walk(child, depth + 1)


def total_cost(record):
    return sum(r["attrs"].get("cost_usd", 0.0) for _, r in walk(record))


def print_trace(record):
    for depth, r in walk(record):
        a = r["attrs"]
        name = r["name"] if "tool" not in a else f"{r['name']} {a['tool']}"
        ms = r["end_ms"] - r["start_ms"]
        line = f"{'  ' * depth + name:<24}{ms:>6} ms"
        cost = total_cost(r) if depth == 0 else a.get("cost_usd")
        if cost is not None:
            line += f"  ${cost:.5f}"
        if "gen_ai.request.model" in a:
            line += (f"  {a['gen_ai.request.model']}: in {a['gen_ai.usage.input_tokens']}"
                     f" (cache read {a['gen_ai.usage.cache_read.input_tokens']})"
                     f" out {a['gen_ai.usage.output_tokens']}")
        print(line)


def main():
    clock = Clock()
    tracer = Tracer(clock)
    simulate_turn(tracer, clock)
    trace = tracer.store[0]
    spans = sum(1 for _ in walk(trace))
    print(f"trace store: {len(tracer.store)} trace, {spans} spans")
    print_trace(trace)

    llm = trace["children"][2]
    a = llm["attrs"]
    total, read = a["gen_ai.usage.input_tokens"], a["gen_ai.usage.cache_read.input_tokens"]
    print(f"\ncache-hit rate of llm_call: {read} / {total} = {read / total:.1%}")
    print(f"same rate over Anthropic's input_tokens alone: {read} / {MAIN_USAGE['input_tokens']}"
          f" = {read / MAIN_USAGE['input_tokens']:.1%} (wrong denominator)")
    print("\nllm_call as stored:")
    print(json.dumps({k: v for k, v in a.items()}, indent=1))


if __name__ == "__main__":
    main()
