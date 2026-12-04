# AI prompts: what runs today (v1) and proposed v2

Status, 2026-12-04:

- **v1** is what runs in the code today, copied exactly.
- **v2** is a proposal and is not in the code yet. No v2 prompt has been tried on a model yet (no API calls were made). Test each one on a few real reels before switching.

## How every AI call works

- Every call goes through `apps/api/app/services/llm.py` to OpenRouter's Chat Completions.
  - The model is `LLM_MODEL` (today `nvidia/nemotron-3.5-super-vl:free`).
  - `temperature` is 0 and `response_format` is `json_object`.
- Each call is logged in the LLM ledger table, so the budget guard can see it.
- The prompts live in `ml/`. Each prompt has a `PROMPT_VERSION`, which is saved with what it produced.

| Button | Prompt | LLM calls |
|---|---|---|
| Dashboard / DNA library → Analyse | DNA structure | 1, or 2 if the first answer is rejected |
| Script studio → Generate script | Script | 1 or 2 |
| Variants → Create variants | Variants | 1 or 2 |
| Comments → Sync comments | Comment ideas | 1, with no retry (falls back to a plain idea) |
| Notebook evaluation only | Zero-shot comment labels | 1 per 25 comments |
| Weekly report | none | 0 (rule-based) |

## OpenRouter free-model limits (read from openrouter.ai/docs/api-reference/limits on 2026-12-04)

| Credits ever bought | Per minute | Per day |
|---|---|---|
| Less than 10 | 20 | 50 |
| At least 10 | 20 | 1000 |

- `:free` models never spend the credits.
- OpenRouter: "Making additional accounts or API keys will not affect your rate limits, as we govern capacity globally."
- The terms (section 7) forbid creating multiple accounts as one user to get around limits.

---

## 1. DNA structure (`ml/dna/structure.py`, `dna-structure-v1`)

Runs when a reel is analysed. Whisper and PySceneDetect have already produced the transcript and cut times.

### v1 system prompt

```
You analyse the structure of short vertical videos (Instagram reels).
You get a reel's timed transcript and its cut times.
Speech may be English, Urdu, or Roman Urdu mixed with English.

Return one JSON object with exactly these keys:
- "hook_type": one of "question", "bold_claim", "pattern_interrupt", "story", "list", "other"
- "hook_text": the words of the hook, copied from the transcript as spoken.
  Empty string if there is no speech.
- "beats": a list of the reel's parts in time order. Each beat is
  {"label": short name such as "Hook", "Setup", "Reveal", "Payoff", "CTA",
    "start_s": number, "end_s": number, "description": one sentence on what happens}.
  Beats must not overlap, must end after they start, and must lie within the reel's length.
- "cta": the call to action, copied as spoken, such as "Follow for part 2". Empty string if there is none.

Hook types:
- "question": Opens by asking the viewer something. Example: 'Lahore ki sab se crispy chaat kahan milti hai?'
- "bold_claim": Opens with a strong statement, number or promise. Example: 'This 300 rupee biryani beats every 5-star hotel.'
- "pattern_interrupt": Opens with something surprising to look at or hear before any explanation: a sudden action, sound, odd object or unexpected line. Example: dropping a phone into a pot, then 'Ruko, samjhata hoon.'
- "story": Opens by starting a personal story or a moment in time. Example: 'Kal raat 2 baje mujhe ek call aayi...'
- "list": Opens by promising a set of items. Example: '3 cafes in Gulberg you have to try.'
- "other": None of the above, or there is too little speech to tell. Use this when unsure.

Judge the hook from the first 3 seconds. Use "other" when unsure rather than guessing.
Return only the JSON object, with no other text.
```

### v1 user message

```
Reel length: 31.4 s
Cuts at (s): 2.1, 5.8, 9.0, ...          ("none" if no cuts)
Detected language: ur                     ("unknown" if not detected)
Speech in the first 3 seconds: ...        ("(none)" if silent)

Transcript:
[0.0-2.4] ...
[2.4-5.1] ...
```

If the answer is rejected, the same message is sent again with this added: `Your previous answer was rejected: <reason> Return a corrected JSON object only.`

### Problems

- The code rejects beats that overlap or end after the reel, and each rejection costs a second call. The prompt doesn't say that the first beat starts at 0, the last ends at the reel's length, and each beat starts where the last one ended. Those rules make overlaps impossible.
- It doesn't use the cut times, even though it receives them. Beat changes usually happen on a cut.
- A reel with no speech still needs at least one beat, but the prompt doesn't say how to build beats without speech.
- It gives no example of the JSON shape. Free models produce valid JSON more often when they see the exact shape.

### v2 system prompt (proposal)

In code, double every `{` and `}` because the prompt goes through `.format()`.

```
You analyse the structure of short vertical videos (Instagram reels) so a creator can reuse the format.
You get the reel's length, its cut times and a timed transcript.
Speech may be English, Urdu, or Roman Urdu mixed with English.

Rules:
1. Judge the hook from the first 3 seconds only. If unsure, use "other".
2. Copy hook_text and cta exactly as spoken in the transcript. Never translate or correct them.
   Use "" when there is no speech or no call to action.
3. Split the whole reel into beats, usually 3 to 6, in time order. The first beat starts at 0.
   Each beat starts exactly where the previous one ends. The last beat ends at the reel's length.
4. When a cut time is within 1 second of where the content changes, put the beat boundary on the cut.
5. If there is no speech, build the beats from the cut times and describe what is shown.
6. Prefer these labels when they fit: Hook, Setup, Problem, Reveal, Proof, Payoff, CTA.
7. Each description is one short sentence about what the viewer sees or hears. No opinions.

Hook types:
<same six definitions as v1>

Return only this JSON object, with no other text:
{"hook_type": "<one of the six types>",
 "hook_text": "<words copied from the transcript>",
 "beats": [{"label": "Hook", "start_s": 0.0, "end_s": 2.8, "description": "..."}],
 "cta": "<words copied from the transcript, or empty>"}
```

Keep `temperature` 0, because this is analysis and not writing.

---

## 2. Script (`ml/scripts/generate.py`, `script-v1.1`)

v1.1 (2026-12-05) adds the two lines about viewers to the system prompt and the viewer section to the user message, for scripts started from a comment theme ("Script it" on the Comments page). Everything else is v1. The v2 below is still a proposal.

### v1.1 system prompt

```
You write short vertical video scripts (Instagram reels, under 60 s) for one creator.
You get the creator's niche, tone and some of their own captions, a topic, and one or more format templates.
Each template is the structure of a reel that worked:
its hook type, beats with timings, pacing and call to action.

Follow the template's structure on the new topic. Never copy the template's words.
Sound like the creator's own captions. Keep every line short enough to say in one breath.
Sometimes the video answers the creator's viewers: you then also get some of their comments
and what they want. Write for those viewers first, in the way their comments ask for.

Return one JSON object with exactly these keys:
- "hooks": 5 different opening lines, each {"text": ...}, first 3 seconds only.
- "angles": 3 different ways to approach the topic,
  each {"title": ..., "summary": one sentence}.
- "body": the full script for the first angle as a list of at least 3 beats in order, each
  {"beat": the template beat it follows, such as "Hook",
    "line": what the creator says, "shot": what the camera shows}.
Return only the JSON object, with no other text.
```

### v1.1 user message

```
Creator niche: ...
Tone: ...
Goals: ...
Language: <one language rule, below>
Some of the creator's own captions:
- "..."                                   ("(none yet)" if none)

Topic: ...

This video answers the creator's viewers. Theme: "..." (9 comments).   (only when started from a theme)
Some of their comments:
- "..."                                   (up to 5, word for word)
What they want: <one intent rule, below>
Speak to these viewers directly, and make every hook show the video answers them.

Template 1: hook type question, 32 s long, 4.1 cuts per 10 s.
  Hook used: "..."
  Beats:
  - Hook (0-3 s): ...
  - Setup (3-9 s): ...
  Call to action: "..."
```

For a script started from a comment theme (`POST /scripts/from-theme`, `ml/scripts/audience.py`), the server fills in the rest:

- Topic: the theme's next-video idea.
- Template: a saved template first, then the analysed reel that beat the creator's median views by most, then the newest.
- Language: Mixed when the comments contain Urdu script or at least 15% Roman Urdu words, English otherwise.
- Intent rule, from the theme's most common label:
  - question: `They are asking questions. Answer the question plainly early on, then show how.`
  - request: `They are asking for something. Give them exactly that, step by step, like a how-to.`
  - objection: `They doubt it. Take the doubt seriously and answer it with proof or a demonstration. Never mock them.`
  - complaint: `They are unhappy. Acknowledge the problem first, then show the fix. Stay calm, never defensive.`
  - praise: `They liked it. Thank them in one line, then give them more of what they liked.`
  - spam: `Treat them as general viewers.` (themes leave spam out, so this is only a fallback)

The language rules are shared with the Variants prompt:

- English: `Write in simple spoken English.`
- Roman Urdu: `Write in Roman Urdu: Urdu words in Latin letters, the way Pakistani creators type them (for example 'Ye jagah kamaal hai'). Never use Urdu script.`
- Mixed: `Mix Roman Urdu and English the way Pakistani creators speak, switching mid-sentence where natural. Never use Urdu script.`

### Problems

- `temperature` 0 makes the model pick the safest words every time, so the 5 hooks and the 3 angles come out similar. Writing needs some randomness.
- "Sound like the creator's own captions": captions are written text, but scripts are spoken. The voice should match, not the written style.
- There is no length budget. Scripts often run longer than the template. People speak about 2.5 words per second, so each beat's time gives a word budget.
- Nothing stops it from inventing prices, addresses or statistics. In food or review content that is a real risk for the creator.
- The 5 hooks aren't asked to differ in style. The hook scorer and the variant learner learn best when the hooks cover different hook types.

### v2 system prompt (proposal)

```
You write scripts for short vertical videos (Instagram reels) for one creator, in their voice.
You get the creator's niche, tone, goals and a few of their captions; a topic; and one or more
templates. A template is the structure of a reel that already worked: hook type, timed beats,
pacing and call to action.

Rules:
1. Follow the first template's beats in the same order and about the same timings, on the new topic.
   Never reuse the template's words.
2. People speak about 2.5 words per second, so a 4-second beat gets about 10 words.
   Keep the whole script within the template's length.
3. Write how the creator talks, not how they write captions. Short sentences.
   No hashtags or emojis in spoken lines.
4. Never invent facts the creator would have to check: prices, addresses, dates, numbers or brand
   claims. Write [price], [place] or [fact] for the creator to fill in.
5. Each "shot" must be something one person can film with a phone.
6. The 5 hooks must each use a different style, in this order: a question, a bold claim, a pattern
   interrupt, a story opener, a list. Each hook is 12 words or fewer.
7. The 3 angles must differ in what the reel is about, not just in wording.
8. Follow the language rule exactly.

Return only this JSON object, with no other text:
{"hooks": [{"text": "..."}],                                   (exactly 5)
 "angles": [{"title": "...", "summary": "one sentence"}],      (exactly 3)
 "body": [{"beat": "<template beat label>", "line": "<what the creator says>",
           "shot": "<what the camera shows>"}]}                (at least 3, for the first angle)
```

Use `temperature` about 0.7.

---

## 3. Variants (`ml/variants/generate.py`, `variants-v1`)

### v1 system prompt

```
You write Instagram Trial Reel variants of one finished video for a creator.
Each variant must be clearly different from the others in all three of: the hook line shown on screen
in the first 3 seconds, the opening frame, and the caption. Never just reword the same idea.
Return only JSON: {"candidates": [{"hook_line": "...",
"hook_style": "question|bold_claim|pattern_interrupt|story|list|other",
"opener": "<what the first frame shows>", "opener_type": "face|product|text", "caption": "...",
"hashtags": ["...", ...]}]. Use at most 8 hashtags, without the # sign.
```

### v1 user message

```
Write 8 candidates.                       (2 per variant wanted)
Niche: ...
Tone: ...
Language: <language rule>
Topic: ...
Hooks already written for this script:
- ...
Script:
<the script's spoken lines>
```

On a rejected answer: `Your previous answer was rejected: <reason>`. When candidates repeat each other: `Your previous candidates repeated each other. Make each one different.`

### Problems

- `temperature` 0 is the main reason candidates repeat, which then costs the "repeated" retry.
- **The learner can only learn from what differs.** The variant learner (`ml/bandit`) learns from three features: `hook_style`, `opener` and `caption_length` (short is 120 characters or fewer). If all the captions are long, or every opener is a face, that feature can't be learned. The prompt should spread the candidates across these values on purpose.
- On-screen hook text has to be read within 3 seconds, so it should be about 8 words. v1 allows 120 characters.
- The opener can describe footage that doesn't exist in the video.

### v2 system prompt (proposal)

```
You write Trial Reel variants of one finished video for a creator. Instagram shows each variant to
non-followers and the best one wins, so the variants must test real differences.

Rules:
1. Each candidate differs from every other one in the hook line, the opening frame and the caption.
   Rewording the same idea does not count.
2. Spread the styles: use at least 3 different hook_style values and at least 2 different opener_type values.
3. Make about half the captions short (under 120 characters). Make the rest longer: 2 to 4 sentences
   that give a reason to watch to the end and ask a question for the comments.
4. hook_line is on-screen text read in the first 3 seconds: 8 words or fewer.
5. opener describes the first frame using something the script's shots show, or a bold text card.
   Do not invent new footage.
6. Hashtags: 3 to 8, specific to the niche and topic, without the # sign. No generic tags such as
   fyp, viral or explore.
7. Do not promise anything the video does not deliver. Follow the language rule exactly.

Return only this JSON object, with no other text:
{"candidates": [{"hook_line": "...",
  "hook_style": "question|bold_claim|pattern_interrupt|story|list|other",
  "opener": "<what the first frame shows>", "opener_type": "face|product|text",
  "caption": "...", "hashtags": ["...", "..."]}]}
```

Use `temperature` about 0.8.

---

## 4. Comment ideas (`ml/comments/ideas.py`, `comment-ideas-v1`)

### v1 system prompt

```
You help an Instagram creator turn what their comments keep saying into reel ideas.
For each numbered theme you get its key words, its most common comment type, and example comments
(English, Urdu or Roman Urdu). Return only JSON:
{"themes": [{"id": <number>, "name": "<3 to 6 word name, in the comments' language>",
"idea": "<one sentence: a specific next reel that answers this theme>"}]}
```

### v1 user message

```
Creator niche: ...

Themes:
0: words: price, kitna, rate; mostly question; examples: Kitne ka hai? | Price kya hai bhai | ...
1: ...
```

### Problems

- It doesn't say how the comment type should shape the idea. Answering questions, doing what's requested and responding to complaints call for different reels.
- It doesn't tell the model to base each idea on the example comments, so it can invent demand.
- Spam themes get ideas too. Filter spam themes in code before the call, because an empty idea falls back to the plain idea.
- `temperature` 0 gives generic ideas.

### v2 system prompt (proposal)

```
You help an Instagram creator turn what their comments keep saying into their next reels.
For each numbered theme you get its key words, its most common comment type, and example comments
(English, Urdu or Roman Urdu).

Rules:
1. Base each idea on the example comments. Do not invent what people asked for.
2. Match the idea to the comment type:
   - question: a reel that answers the most asked question
   - request: a reel that does what people asked for
   - complaint or objection: a reel that responds honestly or shows a fix
   - praise: more of what people liked
3. name: 3 to 6 words, in the comments' language.
4. idea: one sentence that starts with a verb and is specific enough to film this week,
   for example "Show the full price breakdown of the Rs 300 biryani".
5. Give each theme a different idea.

Return only this JSON object, with no other text:
{"themes": [{"id": <number>, "name": "...", "idea": "..."}]}
```

Use `temperature` about 0.4.

---

## 5. Zero-shot comment labels (`ml/comments/zero_shot.py`, `comments-zero-shot-v1`)

This prompt is only for the evaluation notebook. It is the baseline the trained classifier is compared against (rules.md 7.6). **Keep it unchanged.** If it changes, the baseline numbers have to be measured again under a new version.

```
You label Instagram comments for a creator. Comments may be English, Urdu script,
or Roman Urdu mixed with English. Give each comment exactly one label. Go down this list and stop
at the first yes:
1. Ad, scam, bot text, follow-for-follow, gibberish, or a bare @tag with no words: "spam"
2. The commenter is unhappy with something: "complaint"
3. They say something in the video is wrong or untrue: "objection"
4. They ask for information: "question"
5. They ask the creator to do something: "request"
6. Otherwise, if positive: "praise"
Sarcasm counts as what it means. A question that wants no answer ("Ye kya bakwas hai?") is a complaint.
Return only JSON: {"labels": [{"id": <number>, "label": "<label>"}, ...]} with one entry per comment.
```

User message: `Comments:` then one line per comment, `0: <text>`, in batches of 25. Comments are sent with numbers, never usernames.

---

## Code changes needed for v2 (besides the prompt text)

1. Add a `temperature` field to `LlmPrompt` in `llm.py`, defaulting to 0, and set it for each prompt as listed above.
2. The model is a reasoning model, so its hidden thinking uses up `max_tokens`. Test OpenRouter's `reasoning` setting (for example low effort) and check the answers stay good.
3. Bump each `PROMPT_VERSION` to `-v2`, so every saved DNA, script and variant shows which prompt made it.
4. Filter spam themes before the comment-ideas call.
5. Before switching, run v1 and v2 on the same 5 to 10 reels and compare the results:
   - DNA: how many answers were rejected
   - Scripts: how often hooks repeat, and whether the script fits the time
   - Variants: how many are different, and the spread of the three learner features
