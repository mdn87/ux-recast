# From a task to a test

## Return to a changed list

Open a filtered record, insert a new row above it and return. Can you continue on the intended record without searching again? Compare an immediate return by stable key with the same return plus an optional change cue. Check active control, filter, exact membership, attainable reading offset and the next action independently. If the item is missing, distinguish delayed results from a confirmed removal.

Use `ux-recast toolkit show return-to-record --view scenarios` for the [state table and alternatives](scenarios.json). Keep the answer and expected outcome in the design record, outside the walkthrough prompt.

## See where material was removed

A visitor can see a rough stone and a polished one. Separate photos leave them guessing which corners disappeared. A good baseline pairs aligned views at the same scale and labels the differences.

Three possible starting points are the maker at work, a gallery of finished pieces and a stone a visitor can manipulate. Follow the question about material through the third path. As the visitor changes the cut, hold the original outline still. Rotate the object and outline together so a second angle can reveal what the first hides. A magnifier enlarges detail but leaves the alignment problem intact. Remove it if a larger view and ordinary zoom suffice.

Offer labelled stages, a reset, keyboard rotation and a description of the removed regions for each view. Use illustrative geometry only for shape. Without calibrated inputs it cannot establish weight or yield. On a different specimen, ask which corner changed most and whether that answer holds from another angle. Drop the model if the paired views answer as well with less effort.

## Trace a policy change

An archivist needs to find when a clause first appeared and whether it survived a later edit. Three adjacent excerpts with dates, stable clause identifiers and explicit additions and removals form a strong baseline. With a long history, selecting one clause could align all its versions while keeping the chosen revision in view. A playback animation forces the reader to remember earlier text.

Only align records with reliable identity. Mark a gap as unknown and expose the original documents. Provide a keyboard-selectable clause list and a chronological table with the same dates and change text. On an unfamiliar policy where a clause was removed and later reinstated, ask when it first appeared and which editions omit it. Reject the alignment if it hides the interruption or misrepresents a renamed clause.

## Leave a short task alone

A customer wants an order number for a call. Show the complete selectable value beside a copy button with accessible confirmation and a manual fallback. A timeline of the order adds no useful evidence for this task. End the exploration here.

## Try a coverage decision

Use the [coverage sketch](../scripts/coverage_sketch.py) with [its HTML template](../assets/coverage.html) when comparing independent choices that remove one resource for a slot. From the skill directory run `python scripts/coverage_sketch.py cases.json --out study.html`. Use a new output path. The result opens offline.

```json
[
  {
    "name": "Workshop",
    "question": "When can we stop line B?",
    "context": "Each line handles one equivalent unit of work.",
    "remove": "B",
    "slots": [
      {"label": "10:00", "available": ["A", "B"], "need": 2},
      {"label": "10:30", "available": ["A", "B", "C"], "need": 2}
    ]
  }
]
```

Use sanitized data. Keep names unique within a slot and include the resource being removed. Use `null` for an unknown requirement. Add a different case to the array for transfer and an optional `start` matching one slot label. The example assumes interchangeable resources and a single absence. Do not infer skills, attendance or multi-slot constraints.

Show the table and preview separately before comparing them together. Alternate which version comes first. On a new case ask which slot works and why, without suggesting a control. Keep the table if it supports equally accurate decisions with as little effort. On other tasks, reuse the idea of computing the answer once for both views and change the representation to match the subject.
