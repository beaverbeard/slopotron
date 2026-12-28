[Русский](README.md) · [English](README.en.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/brand/cover-en-dark.svg">
  <img src="assets/brand/cover-en-light.svg" alt="Slopotron — Built specifically for Russian." width="1280">
</picture>

# Slopotron

**Built specifically for Russian.** Clears out the AI slop and clichés everyone is sick of.

[How to install](#how-to-install) · [Example tasks](#example-tasks) · [Research](#research)

## Research

- **September corpus study.** The main human sample contained **459 post records**. The two comparison series contained **989 outputs from nine models**. The results helped revise the rule on sentence fragments. A fragment alone no longer triggers a suggestion to merge it into the neighboring sentence.
- **Research for 2.0.** We reviewed **700 additional publications, studies, and discussions**, including **571** in the Russian-language subset. We turned **3,475 observations** into an atlas of **100 editorial questions**.

We developed and tested the rules from June to December 2026. [What we studied at each stage (in Russian)](docs/RESEARCH.md)

## How it works

Give Slopotron an existing text. It looks for empty introductions, stock grandiosity and AI tropes: familiar images and phrases that stand in for a specific thought. It points them out and suggests focused replacements that preserve your meaning and style.


On the second pass, Slopotron can use a local marker scan. The script runs on Python 3 without network access or third-party packages. Slopotron checks each match in context and uses the reference checklists directly when the script is unavailable.

## Example tasks

### Remove AI clichés

> Check this text with Slopotron for AI clichés and formulaic wording. Suggest focused edits while preserving my meaning and tone.

### Inspect findings before editing

> Find AI writing patterns in this text without rewriting it yet. Show passages and explain each flag. Do not classify the text as machine-written from one phrase.

### Clean up an email

> Remove empty introductions and formulaic grandiosity from this email. Preserve the facts, request, form of address and approved wording.


### Review interface copy

Use `text_type: interface` for screens, forms, landing pages, and product emails. Slopotron matches the tone to the purpose of each element and preserves actions, product facts, and established terms.

## How to install

### For agents

Claude Code, Codex / ChatGPT Desktop, Cursor, GitHub Copilot, Gemini CLI — give your agent this instruction:

```text
Install the Slopotron skill:
https://github.com/beaverbeard/slopotron

Use it whenever we write or edit texts.
```

<details>
<summary>More options</summary>

Agent-specific setup: [Claude Code](docs/OTHER-APPS.en.md#claude-code), [ChatGPT Desktop / Codex](docs/OTHER-APPS.en.md#codex), [Cursor](docs/OTHER-APPS.en.md#cursor), [GitHub Copilot](docs/OTHER-APPS.en.md#copilot), [Gemini CLI](docs/OTHER-APPS.en.md#gemini-cli).

### ChatGPT, Claude or Gemini in a browser

Download [this skill’s package](docs/downloads/slopotron.zip). It includes the instructions, scripts and resources.

- **ChatGPT:** create a project and add the instructions and resources from the extracted package. [Step by step](docs/OTHER-APPS.en.md#chatgpt).
- **Claude:** enable code execution and upload the ZIP in Customize → Skills. [Step by step](docs/OTHER-APPS.en.md#claude).
- **Gemini:** open Customize → Skills → Create → Upload and upload the package. [Step by step](docs/OTHER-APPS.en.md#gemini).

Available stages depend on the tools in your app. [Check readiness](docs/OTHER-APPS.en.md#readiness).

### Better still: the whole Redkollegiya toolkit

Install [Redkollegiya](https://github.com/beaverbeard/redkollegiya) with all eight skills. It selects the tools for writing, editing and proofreading. Give your agent this instruction:

```text
Install Redkollegiya and the complete set of eight editorial skills:
https://github.com/beaverbeard/redkollegiya

Use them whenever we write or edit texts.
```

</details>


## When your input is needed

A single phrase does not prove who wrote a text. Identify protected authorial phrases separately and review the proposed replacements.

## Inside the toolkit

Slopotron handles one part of the writing workflow. Start with [Redkollegiya](https://github.com/beaverbeard/redkollegiya) for the complete process; it selects the tools for the task.

<picture>
  <source media="(prefers-color-scheme: dark) and (max-width: 600px)" srcset="assets/brand/system-map-en-dark-narrow.svg">
  <source media="(prefers-color-scheme: dark)" srcset="assets/brand/system-map-en-dark.svg">
  <source media="(max-width: 600px)" srcset="assets/brand/system-map-en-light-narrow.svg">
  <img src="assets/brand/system-map-en-light.svg" alt="Editorial workflow: Slopotron" width="1280">
</picture>

These eight skills make up the writing toolkit. Below are their responsibilities and links to their repositories.

| Skill | What it helps you do |
|---|---|
| [Редколлегия / Redkollegiya](https://github.com/beaverbeard/redkollegiya) | Writes and edits texts, from the first draft through fact-checking and final proofreading. |
| [Виноградов / Vinogradov](https://github.com/beaverbeard/vinogradov) | Helps AI write in your style by analysing your texts and building an author voice profile. |
| [Бахтин / Bakhtin](https://github.com/beaverbeard/bakhtin) | Writes posts, emails and articles from your brief and material in the style you need. |
| [Чуковский / Chukovsky](https://github.com/beaverbeard/chukovsky) | Edits texts by improving structure, fixing gaps in logic and removing bureaucratic wording. |
| [Аграновский / Agranovsky](https://github.com/beaverbeard/agranovsky) | A fact-checking skill for texts. Checks numbers, dates, quotes and links, and shows sources. |
| [Слопотрон / Slopotron](https://github.com/beaverbeard/slopotron) | Clears out the AI slop and clichés everyone is sick of. |
| [Розенталь / Rozental](https://github.com/beaverbeard/rozental) | A proofreading skill: checks and corrects texts. Finds mistakes in spelling, punctuation and grammar. |
| [Мильчин / Milchin](https://github.com/beaverbeard/milchin) | A typography skill: formats text to Russian typesetting rules. Checks quotes, dashes and spacing. |

## The riidaktor newsletter

In riidaktor, we explore how to write and edit texts with AI.

Learn to give clearer briefs, retain your own voice and spot invented details. Take the techniques into your workflow to spend less time reworking drafts and publish with more confidence.

[Subscribe to the newsletter →](https://redaktozavr.ru/rAIdactor?utm_source=skills)


## Compatibility and source

Check the tools available in your app when setting up. The English page translates the documentation.

[SKILL.md](.claude/skills/slopotron/SKILL.md) · [MIT](https://github.com/beaverbeard/slopotron/blob/f29df86f0868d787cefa2ee2f9781d0ef635aa0c/LICENSE)
