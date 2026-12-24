# Working-draft sync with Overleaf

The local manuscript remains the working source. This workflow exchanges a selected set of paper files with one Overleaf Cloud project through a separate Git bridge. It never connects the entire research repository to Overleaf.

**Every upload needs explicit PI permission for the exact prepared draft and destination.** Prepare and show the concrete diff first. An instruction to set up sync, edit the draft, compile it, or generally keep it synchronized does not authorize a push. Past approval does not authorize a later push. Do not schedule uploads or bypass the gate through raw Git, the browser, an API, GitHub synchronization or another tool.

## Set up a project

1. Obtain the existing project's Git URL from Overleaf's **Integrations → Git** dialog. Git integration requires the relevant account/project feature access. The current hosted service uses `main`; older projects/clones may use `master`. The helper discovers the advertised branch unless the configuration names one. See [Overleaf Git integration](https://docs.overleaf.com/integrations-and-add-ons/git-integration-and-github-synchronization/git-integration) and [feature access](https://docs.overleaf.com/getting-started/free-and-premium-plans/premium-features).
2. Authenticate privately through a secure Git credential helper, using username `git` and an Overleaf Git authentication token. Do not put tokens in chat, commands, URLs, config, reports or version control. The helper disables interactive credential prompts; configure credentials outside the agent first. See [Overleaf token authentication](https://docs.overleaf.com/integrations-and-add-ons/git-integration-and-github-synchronization/git-integration/git-integration-authentication-tokens).
3. Run `python3 scripts/overleaf_sync.py template` for an offline starter mapping using `project-layout.json`. Save it to `.clo-author/state/overleaf/config.json` and replace the placeholder URL. The generic `templates/overleaf.example.json` and example below illustrate the default layout. Add **every exact file** needed to compile the working paper to `files`; remove optional starter entries if those files do not exist. Keys are local paths; values are Overleaf paths. No globs or directory recursion are accepted.

```json
{
  "url": "https://git@git.overleaf.com/PROJECT_ID",
  "branch": null,
  "main": "main.tex",
  "files": {
    "manuscript/main.tex": "main.tex",
    "manuscript/latexmkrc": "latexmkrc",
    "manuscript/sections/introduction.tex": "sections/introduction.tex",
    "manuscript/preambles/packages.tex": "preambles/packages.tex",
    "Bibliography_base.bib": "Bibliography_base.bib"
  },
  "delete": []
}
```

Add the paper's other sections, style files, fonts and approved figures/tables explicitly. Sources are limited to files under the configured manuscript directory, the configured bibliography and root bibliographies; the configured talks directory, talks, Quarto and replication folders are excluded. Hidden files, raw data, internal reports, symlinks and hard-linked sources are refused. `delete` lists exact remote files intentionally removed; unmapped remote files are preserved. Removing a mapping alone does not delete an Overleaf file. Changing the manuscript layout invalidates an existing push plan and requires a new preview and explicit PI approval.

Paths inside TeX must match the selected layout. For example, if the bibliography moves beside `main.tex`, use `Bibliography_base.bib` rather than an explicit `../Bibliography_base.bib` reference. The helper does not rewrite sources or resolve TeX dependencies. Review the prepared `files/` bundle and compile a separate copy before requesting approval; leave the preview unchanged. A remote `latexmkrc` is executable code: inspect incoming build configuration before compiling it. Choose the configured main file and XeLaTeX in Overleaf when connecting the actual paper.

```sh
python3 scripts/overleaf_sync.py status
```

`status` validates configuration offline. There is no Overleaf project or credential embedded in the framework. State, snapshots, plans and receipts are under the existing Git-ignored `.clo-author/state/overleaf/` directory and are not shipped to new projects. Keep that path ignored in customized installations. Git 2.x, Python 3.9+ and a POSIX filesystem are required. This helper supports Overleaf Cloud HTTPS URLs; Server Pro/custom hosts need a separately reviewed extension.

## Bring in coauthor changes

```sh
python3 scripts/overleaf_sync.py pull
```

This fetches the remote revision and saves a **new** `incoming/<revision>-<nonce>/files/` snapshot. It never overwrites the manuscript. Compare the snapshot with local files and reconcile incoming prose under the authorized editing scope before preparing an upload. A pull does not authorize new numerical claims, replacing approved tables/figures, or modifying `PROMOTIONS.md`; those retain their separate evidence and PI promotion requirements. Do not execute scripts found in an incoming snapshot.

This is an explicit review-and-integrate workflow, not unattended bidirectional merging. A prepared upload replaces the mapped remote files with the selected local bytes. Its diff exposes any coauthor text that would be replaced; reconcile that text before asking the PI to approve.

## Prepare and approve one push

```sh
python3 scripts/overleaf_sync.py prepare
```

Preparation fetches the current Overleaf base, stages selected local bytes in the separate bridge, and produces:

- `review.md`: destination, branch, remote revision, plan hash, changed-file summary and main file;
- `diff.patch`: the full outgoing Git diff, including deletions and binary changes;
- `files/`: the complete proposed remote tree for inspection and separate compilation;
- `plan.json`: fingerprints of the configuration, local source files, outgoing tree and diff.

Preparation creates no Git commit or upload. If the remote already matches, it reports `up_to_date` and creates no approval request. The research repository's index, branches and remotes remain untouched.

Show the PI the destination and plan, link the diff and identify any binary additions/replacements/deletions and compilation limitations. Ask for explicit permission for **one push of that plan**. For example, the PI can say “I approve pushing plan `<hash>` to this Overleaf project,” or explicitly approve the single plan just presented. A score, agent recommendation, flag, fabricated quote or “looks good” about editing is insufficient. If the PI has already explicitly authorized that exact prepared plan, carry out that one attempt without asking again.

Only after that instruction:

```sh
python3 scripts/overleaf_sync.py push --plan PLAN_HASH --pi-approval 'ACTUAL PI INSTRUCTION' --approval-ref 'CHAT/MESSAGE REFERENCE'
```

Replace the placeholders with the actual plan and PI instruction. Never invent evidence to satisfy the CLI. This is a standalone invocation, not part of a chained build/publish command. The instruction authorizes the helper's temporary bridge commit and its single Overleaf push; it does not authorize committing or pushing the research repository.

The helper consumes the plan approval for **one attempt**, including failed or interrupted attempts. It checks the 24-hour plan lifetime, configuration, local bytes, preview and remote base, then creates one bridge commit and uses a non-forced single-branch push. Changed inputs or coauthor edits require a new preview and fresh approval. A remote edit racing with the upload causes ordinary Git fast-forward rejection. Do not force it or automatically retry.

`attempt.json` retains the actual approval wording/reference, time, plan, offered commit and outcome. A crash or network error can leave the outcome uncertain: pull/inspect the remote before preparing another attempt. Do not assume failure means nothing reached Overleaf. Pending plans are not portable approvals for another session: the coordinating host must still have the actual PI instruction in context or verified conversation evidence.

## What the controls establish

The helper refuses missing approval fields, stale or consumed plans and mismatched bytes. The shared contract applies to both hosts and all upload routes. The pre-tool guard additionally rejects recognized direct `git push`/`send-pack` commands naming Overleaf, configured Overleaf remotes, and pushes from the bridge. It requires the project helper's push invocation to be standalone. Native hooks must actually be enabled/trusted; see [runtime coverage](runtime/README.md).

**These are workflow controls, not PI identity authentication or a complete network security boundary.** The assistant must verify that the approval came from the PI; someone with filesystem/credential access can fabricate a local receipt or run another uploader. Shell aliases, opaque programs, interactive shells and tools outside native hook dispatch are not exhaustively intercepted. For an enforcement boundary against such actors, the PI must retain the write credential and execute approved pushes in a PI-controlled environment. Never claim that a local test proves live host enforcement, Overleaf access or successful cloud compilation.
