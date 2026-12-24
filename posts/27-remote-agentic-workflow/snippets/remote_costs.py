"""What does a remote coding agent cost in a month, and which bill is larger: the server's or the model's?

Look for two things in the output. For one task, the model costs about forty times as much as the server does
in the same half hour. Over a month, a server that nobody switches off can still be the larger bill, because it
is paid for every hour and works for only a few. No model is called and nothing is rented: this is arithmetic.

Cited values, all consulted 24 December 2026:
- EC2 On-Demand hourly rates, Linux, US East (N. Virginia): AWS, "Amazon EC2 On-Demand Pricing".
- Data transfer from EC2 to the internet: the first 100 GB a month free (shared by all services and most
  Regions), then 0.09 dollars per GB for the first tier in US East (N. Virginia): the same AWS page.
- Hetzner CPX31 (4 shared vCPUs, 8 GB) at a US location: 62.99 euros a month with an IPv4 address, without
  VAT: Hetzner, "Regular Performance". It stays in euros, so it is not added to the dollar amounts.
- Claude Opus 5.6: 4 dollars per million input tokens and 20 per million output tokens; a five-minute cache
  write at 1.25 times and a cache read at 0.05 times the input price: Anthropic, "Pricing" (post 05).
Every value marked ILLUSTRATIVE is a round number chosen for the arithmetic, not a measurement.
"""
import math

EC2 = {                          # instance: (vCPUs, GiB of memory, dollars per hour), cited
    "c6i.large": (2, 4, 0.085),
    "c6i.xlarge": (4, 8, 0.17),
    "c6i.2xlarge": (8, 16, 0.34),
    "c6i.4xlarge": (16, 32, 0.68),
}
MONTH_H = 24 * 365 / 12          # 730 hours: a server left running all month
WORK_H = 8 * 22                  # ILLUSTRATIVE: 8 hours a day on 22 working days, stopped otherwise
HETZNER_CPX31_EUR = 62.99        # euros a month, cited
EGRESS_FREE_GB, EGRESS_RATE = 100, 0.09   # cited
EGRESS_GB = 20                   # ILLUSTRATIVE: what the box sends to the internet in a month

IN, OUT = 4.00, 20.00            # dollars per million tokens, Claude Opus 5.6 (cited)
WRITE, READ = 1.25, 0.05         # cache multipliers on the input price (cited)
CALLS = 64                       # ILLUSTRATIVE: model calls in one thirty-minute agent task
CALL_IN, CALL_OUT = 50_000, 1_000  # ILLUSTRATIVE: input and output tokens of one call, thinking included
CACHED = 0.90                    # ILLUSTRATIVE: share of each call's input read from the cache
TASK_H = 0.5                     # the task's thirty minutes
TASKS = 4 * 22                   # ILLUSTRATIVE: four such tasks a day on 22 working days
FEW_TASKS = 10                   # ILLUSTRATIVE: a quiet month of a small volunteer project


def dollars(tokens, rate, factor=1.0):
    return tokens * rate * factor / 1e6


def task_cost(cache):
    """The model bill of one task: (input or cache reads, cache writes, output), in dollars.

    With the cache, 90% of each call's input is read from it and the rest is written to it.
    """
    out = CALLS * dollars(CALL_OUT, OUT)
    if not cache:
        return CALLS * dollars(CALL_IN, IN), 0.0, out
    read = CALLS * dollars(CALL_IN * CACHED, IN, READ)
    write = CALLS * dollars(CALL_IN * (1 - CACHED), IN, WRITE)
    return read, write, out


def egress(gb):
    """Dollars for data sent to the internet: nothing up to the free allowance, then a rate per GB."""
    return max(0, gb - EGRESS_FREE_GB) * EGRESS_RATE


def tasks_to_match(server_month):
    """How many cached tasks a month until the model bill is at least as large as this server bill."""
    return math.ceil(server_month / sum(task_cost(cache=True)))


if __name__ == "__main__":
    print("EC2 On-Demand, Linux, US East (N. Virginia), consulted 24 December 2026")
    for name, (cpu, mem, rate) in EC2.items():
        print(f"  {name:<12} {cpu:>2} vCPU {mem:>3} GiB  {rate:.3f} $/h  {rate * MONTH_H:7.2f} $ a {MONTH_H:.0f}-hour month")
    xl, big = EC2["c6i.xlarge"][2], EC2["c6i.4xlarge"][2]
    print(f"  c6i.xlarge stopped outside working hours, {WORK_H} h a month: {xl * WORK_H:.2f} $")
    print(f"Hetzner CPX31, 4 vCPU, 8 GB, US: {HETZNER_CPX31_EUR:.2f} euros a month with IPv4, without VAT")
    print(f"egress: {EGRESS_GB} GB a month costs {egress(EGRESS_GB):.2f} $; 150 GB would cost {egress(150):.2f} $")
    print()
    print(f"one thirty-minute task, Claude Opus 5.6: {CALLS} calls of {CALL_IN:,} tokens in and {CALL_OUT:,} out")
    i, _, o = task_cost(cache=False)
    print(f"  {'uncached':<24} input {i:.2f} + output {o:.2f} = {i + o:.2f} $")
    r, w, o = task_cost(cache=True)
    task = r + w + o
    print(f"  {f'{CACHED:.0%} read from the cache':<24} read {r:.2f} + write {w:.2f} + output {o:.2f} = {task:.2f} $")
    server = xl * TASK_H
    print(f"  c6i.xlarge for the same half hour: {server:.3f} $; the model costs {task / server:.0f} times as much")
    print()
    print(f"a month, against a c6i.xlarge at {xl * MONTH_H:.2f} $ (all month) or {xl * WORK_H:.2f} $ (working hours)")
    for n in (FEW_TASKS, TASKS):
        print(f"  {n:>2} tasks: model {n * task:6.2f} $")
    print(f"  the model bill passes a c6i.xlarge left running from {tasks_to_match(xl * MONTH_H)} tasks on, "
          f"a c6i.4xlarge from {tasks_to_match(big * MONTH_H)}")
