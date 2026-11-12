# Note templates

Copy the block for the note you are writing. Replace everything in angle brackets. File names are given with each.

## Video note

File: `01 - Videos\<posted date> - <channel> - <short title>.md`

```markdown
# <channel>: <title>

- Link: <link>
- Channel: <channel>. Length <mm:ss>.
- Posted: <date and time>. <age today; inside the 8-month limit, or the Decision that waived it>
- Video folder: <full path the tool printed>
- Sources: <link to this video's source note>

Status: candidates only. Nothing here is an insight, a workflow or a skill change until the owner says so.

## How I watched it, and the limits

- Tool run: <exit code, captions found or not, frames kept and dropped, number of sheets>
- Read: <transcript, index, which sheets, which single frames>
- Not read: <what, and why>
- What kind of video: <talking head, screen recording, live demo; shown working or only stated>

## What it is about, in plain terms

<two or three short paragraphs>

## Outline

| Time | What |
|---|---|
| <mm:ss> | <one line> |

## Candidates

### C1. <the claim, in our words> (<start> to <end>)
- Problem: <what goes wrong without it>
- Their answer: <what the teacher does>
- How it worked: <shown working, a diagram, or stated only>
- Mistake behind it: <if the teacher gives one>

## Words against screen

- <said and shown; shown but never explained; where they disagree>

## My reading (the agent's reasoning, not from the video)

**What was new to us**

**What we already do**

**Where it does not fit, or needs care**

**How sure I am**

## Questions for the owner

1. <the question that matters most>

<signature: agent, model version, session, clock time with offset>
```

## Source note

File: `05 - Sources\Sources - <posted date> <short title>.md`

```markdown
# Sources: <title>

Video: <channel>, <link>, posted <date>. Video note: <link>.

Nothing below has been opened or read beyond what the video shows.

## Recommended or relied on

| What | Kind | Where in the video | Notes |
|---|---|---|---|
| <name> | <book, repo, site, person> | <mm:ss, spoken or on screen> | <one line> |

## Came up, not recommended

| What | Kind | Where | Notes |
|---|---|---|---|
```

## Reading list

File: `05 - Sources\Reading list.md`. One file for the whole project. Rows are added and updated, never removed; a dropped item gets the status `skipped` and the reason.

```markdown
# Reading list

| # | What | Kind | Recommended by | Where | Who | Status | Notes |
|---|---|---|---|---|---|---|---|
| 1 | <name> | <kind> | <teacher> | <video, mm:ss> | <owner reads, agent studies, or both> | <not started, waiting, in progress, done, skipped> | <one line> |
```

## Insight

File: `02 - Insights\Insight <NNN> - <the claim in a few words>.md`

```markdown
# Insight <NNN>: <the claim, in our words>

- Status: <kept, tried, adopted, dropped>
- Source: <who, which video, the times>. Video note: <link>
- Kind: <about AI itself, or about people and AI working together>

## The problem it answers

## What the source did, and how it worked

## What the owner said

<the owner's ruling and reasons from the conversation, in their words where possible>

## The agent's reading

<marked as the agent's: what was not understood before, any disagreement>

## What it means for us

<a workflow, a skill, an instruction change, or nothing yet; and how it will be tested on our own work>
```

## Decision

File: `06 - Decisions\Decision <NNN> - <what was decided>.md`

```markdown
# Decision <NNN>: <what was decided>

- Date: <date>
- Approved by the owner in these words: "<quote>"
- Based on: <insight or video note link>

## What changes

<the exact file and the exact text added, changed or removed; or the rule waived and for which video>

## Review

<a date to look at whether it worked, and what would count as working>
```

## Session record

File: `Sessions\<date> - <agent> - <topic>.md`. One per working session; add a checkpoint after each finished step.

```markdown
# <date>: <topic>

Goal: <one line>

## Checkpoint 1: <what was finished>

- Did: <what, with file paths>
- Checked: <how>
- Not done or not checked: <what>
- Waiting on the owner: <what>

<signature: agent, model version, session, clock time with offset>
```
