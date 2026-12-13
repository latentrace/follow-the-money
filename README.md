# Follow the Money: Find Public Records (Latent Trace)

A standalone [Agent Skill](https://agentskills.io/) for **follow-the-money and public-records investigations**, extracted from the [Latent Trace toolkit](https://github.com/latentrace/financial-osint) so reporters, OSINT researchers, and investigators can locate public-record sources in any compatible coding or research agent without installing the full toolkit.

[`find-public-records`](skills/find-public-records/SKILL.md) bundles Latent Trace's reviewed catalog of public-record and open-data sources (`references/Data_Catalogue.md`, over 200 reviewed sources covering company owners, beneficial ownership, corporate registries, government contracts, domestic and international courts, legislation, arbitration, campaign finance, lobbying, property, sanctions, and documented closed doors). When asked where a record lives, the agent searches the catalog by word and reports the custodian, join keys, country coverage, cost, API-key requirement, access route, licence, and tier. It holds no records and fetches none.

The skill folder follows the open Agent Skills format (`SKILL.md`), designed for agents that support it (such as Claude Code, Codex, and Cursor).

## What is included

| Skill | What it does | Bundled references |
|---|---|---|
| [`find-public-records`](skills/find-public-records/SKILL.md) | Searches a reviewed catalog of public-record and open-data sources (official custodians, mirrors, aggregators, discovery indices, and closed doors) by word and reports custodians, join keys, coverage, cost, API-key requirements, access routes, and licences. Holds no records and fetches none. | `references/Data_Catalogue.md`, `references/LICENSE-docs` |

## Try it

Once installed, start with prompts like these:

- *"Where can I look up a company's legal entity identifier, or free company registers in Luxembourg that need no API key?"*
- *"Which public sources cover international court decisions, investor-state arbitration, or national legislation outside the United States?"*
- *"Is there a public source for beneficial ownership in Delaware, or is that a closed door?"*

## Install

Install with the Skills CLI:

```sh
npx skills add latentrace/follow-the-money
```

Preview before installing:

```sh
npx skills add latentrace/follow-the-money --list
```

Pin a published release tag:

```sh
npx skills add latentrace/follow-the-money@v0.1.0 --skill find-public-records
```

You can also copy `skills/find-public-records/` straight into your agent's skills directory (for example `.agents/skills/` or `.claude/skills/`) without using `npx`.

## What stays in the full toolkit

This repository ships only the standalone source-catalog skill and its bundled reference document. It carries no shell hooks, no injection gate, no Python data-fetching drivers, no canonical entity graph, no editorial or pre-publication vetting skills, and no MCP catalogue server.

- Need automated public-record drivers, structured entity resolution, graph storage, editorial and pre-publication review skills, or Claude Code security guardrails? Use the full [latentrace/financial-osint](https://github.com/latentrace/financial-osint) (where this skill lives under `lt-catalogue`).
- Working in a ChatGPT or Claude web project with no terminal? Download the project ZIP from the [toolkit releases page](https://github.com/latentrace/financial-osint/releases).

## Syncing from `latentrace/financial-osint`

Verbatim files copied from `latentrace/financial-osint` (`Data_Catalogue.md`, `LICENSE`, and `LICENSE-docs`) can be refreshed and checked with standard-library Python:

```sh
python3 scripts/check_and_sync.py --sync-from ../toolkit
python3 scripts/check_and_sync.py
```

Run the test suite with:

```sh
pytest -q
```

## Disclaimers

- **No warranty on sources or outputs.** `Data_Catalogue.md` lists third-party custodians, mirrors, aggregators, and discovery indices whose URLs, fees, terms, and access rules change. Latent Trace makes no warranty about accuracy, completeness, or current access terms; verify every source and comply with each custodian's terms and applicable law yourself.
- **No endorsement.** This repository is not affiliated with or endorsed by any listed public-record custodian, aggregator, or agent vendor named in this README.

## Licences

- The skill and scripts are licensed under the Apache License, Version 2.0 ([LICENSE](LICENSE)).
- This README and `skills/find-public-records/references/Data_Catalogue.md` are licensed under Creative Commons Attribution 4.0 International ([LICENSE-docs](LICENSE-docs)).
- See [REUSE.toml](REUSE.toml) and [NOTICE](NOTICE) for full path-level attribution.
