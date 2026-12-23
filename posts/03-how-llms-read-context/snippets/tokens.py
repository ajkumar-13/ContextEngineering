"""Into which pieces does a tokeniser cut a text?

The script splits four short strings into tokens with tiktoken, OpenAI's tokeniser library, and prints
the pieces of each. In the output, compare the two lines for "strawberry": a space in front of the word
changes how many tokens it becomes. No model is called.
"""
import tiktoken

enc = tiktoken.get_encoding("o200k_base")  # the encoding tiktoken uses for GPT-4o

TEXTS = ["context engineering", "strawberry", " strawberry", "tokenisation"]

for text in TEXTS:
    ids = enc.encode(text)  # a token is a number: its place in the vocabulary
    pieces = [enc.decode([i]) for i in ids]  # one token at a time, back to the text it stands for
    unit = "token" if len(ids) == 1 else "tokens"
    print(f"{text!r:23} {len(text):2} characters -> {len(ids)} {unit}: {pieces}")
