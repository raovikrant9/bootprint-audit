# Processor format

Processors read extract files and write insights to `audits/<company>/03-process/`. They make no web or API calls.

## Inputs

You'll be given an audit folder and the list of extract files to read. Read every file listed, plus `corrections.md` if it's listed. The user's corrections override anything extracted. Use only these files, even if you know other things about the company.

## Call notes

If `01-call-notes.md` exists, read it. It records what the client told the Bootprint team directly, so it outranks public sources: a fact the client stated is `found`, with `call notes` as its source. Only `corrections.md` outranks it. Where the call and public sources disagree, go with the call and say what the public sources showed, as the gap itself can be useful. Treat opinions and plans from the call as the client's own view, not as verified facts.

## Insight shape

Each field you produce has this shape unless your prompt says otherwise:

```json
{
  "value": "the answer, or null if unknown",
  "basis": "found | inferred | unknown",
  "reasoning": "for inferred fields, what the conclusion rests on",
  "sources": ["URLs or provider data points from the extract files"]
}
```

A field that's naturally a list, such as priorities or talking points, keeps the same shape with a list as its `value`; items can carry their own `basis` and `sources` where that helps. `open_questions` is a plain list.

## Counting people

When you count people from `gtm-team.json`, count each person once, leave out anyone whose title clearly belongs to another function (recruiters, engineering, finance, legal, supply chain), and say how you counted. Clay's lists are a floor, never a headcount.

## Rules

- `found` means a source states it directly. Otherwise it's `inferred`, or `unknown` when there's no real evidence.
- Infer where the evidence supports it, because the client will correct it, and say what the inference rests on.
- When sources conflict, say which you trusted and why.
- Provider estimates such as headcount, revenue and traffic are estimates. Don't present them as exact.
- Don't let marketing language through as fact. "Trusted by the world's leading teams" is not an ICP.
- If an extract file reports `status: "failed"` or is missing, say which fields suffer for it.

Finish with a short summary for the lead agent: what you're most and least sure of, and why.
