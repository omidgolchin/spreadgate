# Choosing a band

The band is the range of spread ratios you would accept as
"the same spread": the gate returns `accept` only when the
whole 90% interval fits inside it. The default is [0.80, 1.25].
Choosing it well is a substantive decision, and it must be made
**before** you look at the interval — a band fitted to the
result is a rubber stamp.

## Where [0.80, 1.25] comes from

It is the bioequivalence convention (the FDA's 80–125% rule for
generic drugs), transplanted to spread: the simulated SD may be
20% low or 25% high. The two bounds are reciprocals, so the
band is symmetric on the log scale — too narrow by a factor of
0.8 and too wide by a factor of 1.25 are equally far from
perfect. Whatever bounds you choose, keep them reciprocal
(hi = 1/lo) unless you have a reason for asymmetry the log
scale would hide.

## Questions that set the band

1. **What decision rides on the spread?** If segment sizes feed
   a budget, a 20% spread error may move real money — tighten.
   If the check is a smoke test before deeper validation, the
   default is a reasonable tolerance.
2. **What spread error would change your action?** The band
   edge should sit where your behaviour changes: below it you
   would recalibrate the simulator, above it you would ship.
   If no error would change anything, a gate verdict is
   decoration either way.
3. **Can your design resolve the band you want?** A narrower
   band needs a narrower interval: more units, more draws, or
   both. An abstention against a tight band usually means the
   band outran the data, not that the spread is wrong. The
   abstention's projected widths (at 2× and 4× units) show what
   resolving it would take.

## Failure modes

- **Too wide.** [0.5, 2.0] accepts almost anything with a pulse;
  an `accept` against it says nearly nothing. If you would not
  act on a `refine`, do not widen the band until it stops
  firing — narrow the claim instead ("equivalent within a
  factor of two" is a claim, if it is the one you mean).
- **Too narrow.** [0.95, 1.0526] demands the simulator match
  spread to 5% — a standard most real data cannot certify about
  itself at feasible n. Expect permanent abstentions.
- **Set after the fact.** Choosing bounds so the interval just
  fits converts an equivalence test into a description. If you
  explore with one band, report the band you explored with, and
  confirm with a pre-set band on fresh data before claiming
  equivalence.

## Setting it

In Python, every entry point takes `bounds=(lo, hi)`:

```python
report = sg.report(df, mode="replicates",
                   replicate_scope="seed_only",
                   bounds=(0.85, 1 / 0.85))
```

On the CLI: `spreadgate gate data.csv --band 0.85 1.176
--scope seed_only`. The bounds used are printed inside the
verdict block, inseparably — a verdict never travels without
the band it was judged against.
