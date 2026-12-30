---
type: guide
created: 2026-12-29
tags: [guide, ideas, mobile]
---
# Guide: ideas from the phone

Discuss an idea on your phone with Gemini (through a skill that knows your profile), save it with an iOS Shortcut straight into the vault's GitHub repository, and let the morning routine process it when your PC starts. No computer left on, no new hardware and no paid AI APIs.

## How it works

```
 iPhone                                GitHub                  PC (at startup)
┌─────────────────────┐  Shortcut  ┌────────────────┐ git pull ┌─────────────────────────────┐
│ Discuss with Gemini │──────────► │ your-vault     │────────► │ Morning routine             │
│ "generate the note" │ (GitHub    │ Inbox/         │          │ 1. Related notes (meaning)  │
│ Copy the code block │   API)     │ Idea - ….md    │          │ 2. Second opinion (local)   │
└─────────────────────┘            └────────────────┘          │ 3. You decide in a window   │
                                                               │ 4. Script creates / moves   │
                                                               └─────────────────────────────┘
```

Roles (same principle as the morning routine: the AI advises, you decide, the code executes):
- **Gemini** discusses with you, knowing your profile: good judgement and web search.
- **The Shortcut** only carries the file. It decides nothing.
- **The routine** prepares the decision, but **you decide**. The script only carries out what you choose.

## Step 0 · Google Drive for desktop and the compact profile
1. Install **Google Drive for desktop** and sign in. A new drive appears (e.g. `G:\My Drive`).
2. Create a folder, e.g. `G:\My Drive\AI_Profile`.
3. Set `profile_copy` to that folder in `Agents/Scripts/config_local.json`.
4. Every morning, if your profile changed, the routine regenerates the compact profile and copies it there.

## Step 1 · Create the "Idea screening" Gemini skill
1. In Gemini on the web: **Customise → Skills → New skill**. Name: `Idea screening`.
2. **Files:** add the compact profile from Drive.
3. **Instructions** (adapt them to you):

````
You help me assess ideas. Use the attached profile to know me (background, setup, projects, level, how I like explanations) and adapt your assessment to it. Rules:
- Complete objectivity and realism. Assess feasibility, cost, time, risks and whether something similar exists (search the web when needed). Consider my active projects and any overlap.
- If the idea is unrealistic or crazy, push back with arguments and discuss it with me. Don't agree to please me.
- Propose alternatives or smaller versions when it makes sense.
- If you don't know something, say so. Never make up data or sources.
- If my idea is ambiguous, ask before assessing it. Explain the why.

When I write "generate the note", reply ONLY with a markdown code block (starting with ```markdown and ending with ```) containing the note, with nothing before or after it, in this exact format:

---
type: idea
created: YYYY-MM-DD
origin: gemini
status: to-screen
decision:
tags: [idea]
---
# Short idea title

## The idea
## Discussion summary
## Risks and open questions
## Alternatives
## Assessment
## Proposal
(discard / keep in Resources / turn into a project, and why)

Use today's date in "created". Leave "decision:" empty.
````

**Check:** describe an idea related to one of your projects and see whether it takes it into account. Then write `generate the note`: it must answer with a **code block** (copy button) starting with `---`.

## Step 2 · A GitHub token for the Shortcut
1. GitHub → **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.
2. **Repository access:** only your vault repository. **Permissions → Contents:** *Read and write*. Nothing else.
3. Copy it (shown only once). Add a task with its expiry date to renew it.

**Security:** never paste the token in a chat or a note. If you lose the phone, revoke it on that same page.

## Step 3 · The "Save idea" Shortcut
**Quick way:** open [this iCloud link](https://www.icloud.com/shortcuts/7011ba6b470e4c3c82bb848467bcdf92) on your iPhone, tap **Add Shortcut** and answer the two setup questions (your `user/repo` and your token). The note is saved to the repository's `Inbox/` folder.

**Or build it yourself** in the **Shortcuts** app, new shortcut `Save idea`:
1. **Text** `USER/REPO` → **Set Variable** `Repo`. **Text** `YOUR_TOKEN` → **Set Variable** `Token`. (If you share your copy, add one import question for each of these two Text actions, so nobody gets your token.)
2. **Get Clipboard**.
3. **Replace Text** `^```[a-z]*\n|\n```\s*$` with nothing (*Regular Expression* on) → **Set Variable** `Note`.
4. **Match Text** `(?m)^# (.+)$` in `Note` → **Get Group at Index** 1 → **If** *has any value* → **Set Variable** `Title`. **Otherwise** (no `# ` line, e.g. you copied the rendered text) → **Ask for Input** with the prompt `Idea title` → **Set Variable** `Title` to *Provided Input*.
5. **Current Date** → **Format Date** `yyyy-MM-dd` → `Date`. **Text** `Idea - Date - Title` → **Replace Text** `[\\/:*?"<>|#]` with nothing (regex) → `Name` → **URL Encode** → `NameURL`.
6. **Base64 Encode** `Note` (line breaks: none) → `Content`.
7. **URL** `https://api.github.com/repos/` + `Repo` + `/contents/Inbox/` + `NameURL` + `.md` (insert the variable inline from the bar above the keyboard, not with the `+` button). **Get Contents of URL**: method **PUT**; headers `Authorization: Bearer ` + `Token`, `Accept: application/vnd.github+json`, `X-GitHub-Api-Version: 2022-11-28`; JSON body `message` = `New idea from my phone: Title`, `content` = `Content`, `branch` = `main`.
8. **Get Dictionary Value** `content` → **If** it has any value → **Show Notification** "The idea has been saved in the vault" → **Otherwise** → **Show Result** (to see the error).

Launch it with **Back Tap** (Settings → Accessibility → Touch → Back Tap → Double Tap → Save idea): copy the code block in Gemini, double-tap the back of the phone.

## Step 4 · Decide
- **In the PC window:** after the routine, if there are undecided ideas, a window shows each one with its second opinion: **Project**, **Resources**, **Archive** or **Later**. Open it any time with `pythonw Agents/Scripts/morning_routine.py --ideas` (a desktop shortcut works well).
- **From a chat:** ask an agent with vault access "what ideas do I have to decide?" and tell it "1 project, 2 archive". It only writes `decision:`; the routine carries it out.

## When something breaks
| What you see | What it usually means |
|---|---|
| `Bad credentials` (401) | Token copied wrong, expired or revoked. Check `Bearer ` with a space |
| `Not Found` (404) | Wrong repository name, or the token has no access to it |
| `"sha" wasn't supplied` (422) | A file with that name already exists. Change the title |
| `Invalid URL` with only the file name | The variable was added with `+` in the URL action, creating a second URL |
| The Shortcut asks for the title | You copied the rendered text instead of the code block, so `#` and `---` were lost. Use the block's copy button |
