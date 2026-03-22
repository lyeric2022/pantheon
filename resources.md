# Videos & readings: *Pantheon*, mind uploading, and agent environments

Curated list for the themes in [pantheon-like-ai-environments.md](pantheon-like-ai-environments.md). Links are starting points; availability (paywalls, region) may vary.

---

## Video

### *Pantheon* (show) — trailers & discussion

| Title | Why it’s useful | Link |
|--------|------------------|------|
| *Pantheon* Season 1 trailer (IGN) | Tone, cast, “uploaded intelligence” pitch in two minutes | [IGN — Pantheon exclusive trailer](https://www.ign.com/videos/pantheon-exclusive-season-1-trailer) |
| AMC announcement / press context | Greenlight, “first prime-time animated drama,” Liu source stories | [AMC Networks press — *Pantheon* greenlight](https://www.amcnetworks.com/press-releases/amc-greenlights-first-ever-prime-time-animated-drama-series-pantheon/) |

### Creators & critics (text + some audio)

| Title | Notes | Link |
|--------|--------|------|
| Craig Silverstein interview (audio) | Showrunner on the series | [Spreaker — PANTHEON Craig Silverstein interview](https://en-us.spreaker.com/episode/pantheon-craig-silverstein-interview--51329500) |
| Ken Liu on the adaptation | How the fiction met the writers’ room (article) | [Book and Film Globe — *Pantheon* creator Ken Liu interview](https://bookandfilmglobe.com/television/pantheon-creator-ken-liu-the-bfg-interview/) |
| Ken Liu on TV adaptation (article) | Broader press context | [Bleeding Cool — Ken Liu discusses *Pantheon*](https://bleedingcool.com/tv/pantheon-sci-fi-author-ken-liu-discusses-tv-series-adaptation-more/) |
| *TIME* review | Critical framing of the show’s tech-thriller angle | [TIME — *Pantheon* review](https://time.com/6210082/pantheon-amc-plus-review) |

### Technical: agents, sandboxes, “computer use”

| Title | Why it’s useful | Link |
|--------|------------------|------|
| Anthropic — computer use demo | Short official demo of desktop/browser-style control | [YouTube — Claude \| Computer use for orchestrating tasks](https://www.youtube.com/watch?v=jqx18KgIzAE) |
| Replit — agents & coding (example talk) | Product angle on autonomous coding in sandboxes | [YouTube — Teaching Agents to Code: AI at Replit](https://www.youtube.com/watch?v=vw727qcskUQ) |

*Add from your subscriptions:* channels covering **E2B**, **Modal**, **SWE-agent**, **OSWorld/WebArena**, and **MCP** often publish walkthroughs; search those names on YouTube for the latest.

---

## Readings — fiction & source stories

Ken Liu’s **Singularity / Maddie** sequence is the direct literary DNA of *Pantheon* (uploaded pattern-matching “self,” family, escalation). Stories appeared across anthologies and are collected in broader volumes.

| Piece | Notes | Link |
|--------|--------|------|
| “The Gods Will Not Be Chained” | First of the Maddie sequence; online reprint | [Big Think — Ken Liu short story](https://bigthink.com/high-culture/ken-liu-short-story/) |
| *The Hidden Girl and Other Stories* | Liu collection that includes several Singularity-linked stories (verify TOC for your edition) | [Goodreads — *The Hidden Girl and Other Stories*](https://www.goodreads.com/book/show/43821450-the-hidden-girl-and-other-stories) |

Sequel stories in the same arc (for your own lookup / library): **“The Gods Will Not Be Slain”**, **“The Gods Have Not Died in Vain”** — often cited together with the first as the trilogy spine.

---

## Readings — philosophy & “upload” framing

| Work | Notes | Link |
|------|--------|------|
| Stanford Encyclopedia — “Transhumanism” | Background on enhancement, uploads, ethics (peer-reviewed overview) | [SEP — Transhumanism](https://plato.stanford.edu/entries/transhumanism/) |
| Wikipedia — Mind uploading | Survey + citations (not authoritative alone; good bibliography hop) | [Wikipedia — Mind uploading](https://en.wikipedia.org/wiki/Mind_uploading) |

For a **long-form** AI-risk / capability framing (not specifically *Pantheon*, but overlaps “substrate independence” debates): Nick Bostrom, *Superintelligence* (book; no single canonical URL).

---

## Readings — systems you can actually build

### Sandboxes & computer use

| Resource | Notes | Link |
|----------|--------|------|
| E2B docs | Sandboxed desktops / code for agents | [https://e2b.dev/docs](https://e2b.dev/docs) |
| Anthropic — Computer use (API) | Official tool docs and constraints | [https://docs.anthropic.com/en/docs/agents-and-tools/computer-use](https://docs.anthropic.com/en/docs/agents-and-tools/computer-use) |
| Modal — sandboxes / agents | gVisor-backed sandboxes, agent patterns | [https://modal.com/docs](https://modal.com/docs) |

### Research papers (multi-agent, persistence, sandboxes)

| Paper | Topic | Link |
|--------|--------|------|
| Magentic-One | Multi-agent orchestration (web, code, files) | [arXiv:2411.04468](https://arxiv.org/abs/2411.04468) |
| LMAgent | Large-scale multimodal agent society | [arXiv:2412.09237](https://arxiv.org/abs/2412.09237) |
| ScaleSim | Memory management for large multi-agent sims | [arXiv:2601.21473](https://arxiv.org/abs/2601.21473) |
| CaveAgent | Stateful Python runtime as external memory | [arXiv:2601.01569](https://arxiv.org/abs/2601.01569) |
| TerraLingua | Persistent artifacts in LLM ecologies | [arXiv:2603.16910](https://arxiv.org/abs/2603.16910) |
| LLM-in-Sandbox | Sandbox exploration → general agentic behavior | [arXiv:2601.16206](https://arxiv.org/abs/2601.16206) |

**Code / demo (LLM-in-Sandbox):** [https://github.com/llm-in-sandbox/llm-in-sandbox](https://github.com/llm-in-sandbox/llm-in-sandbox) · [project site](https://llm-in-sandbox.github.io/)

---

## Using this list

- **Fiction first** if you care about *why* the metaphor lands; **docs + papers** if you care about *how* to engineer it safely.  
- This repo’s runnable sketch is **`pantheon_lab`** — see [README.md](README.md).

---

*Last expanded: 2026-03-21.*
