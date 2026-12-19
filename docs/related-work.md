# Related Work and Primary-Source Positioning (Stage 0.5)

All claims, numbers, and descriptions below are verified against primary sources (published PDFs, arXiv XML metadata, OpenReview records, or upstream GitHub repositories) as of December 2026. Any figure or venue detail obtained from a secondary workshop/site summary rather than the primary full-text PDF is explicitly flagged inline.

---

## 1. Foundational Bargaining, Arbitration, and Mediation Theory

Our empirical hypotheses and baseline mechanisms build directly on five foundational results:
- **Nash Bargaining Solution** — John F. Nash Jr., *"The Bargaining Problem"*, *Econometrica* 18(2), pp. 155–162 (1950): characterizes the unique Pareto-efficient, scale-invariant surplus-maximizing agreement $\arg\max (u_A - r_A)(u_B - r_B)$ used by our **Oracle-Nash** upper bound and generalized with secret split $\alpha \in [0.3, 0.7]$ in Agent-Mediate's constrained Nash proposal.
- **Impossibility of Ex-Post Efficient Bilateral Trade under Private Information** — Roger B. Myerson & Mark A. Satterthwaite, *"Efficient Mechanisms for Bilateral Trading"*, *Journal of Economic Theory* 29(2), pp. 265–281 (1983): proves that no budget-balanced, individually rational, incentive-compatible voluntary mechanism can achieve 100% ex-post efficiency when valuations overlap with uncertainty. This explains theoretically why **AM-Eq-Voluntary** must incur positive deal loss (**H5**) under strategic walk-away shading, and why **AM-Eq-Determination** trades voluntary IR guarantees for higher settlement rates.
- **Final-Offer Arbitration (FOA)** — Henry S. Farber, *"An Analysis of Final-Offer Arbitration"*, *Journal of Conflict Resolution* 24(4), pp. 683–705 (1980): models binding arbitration in which the arbiter selects the final offer closer to its equitable reference, inducing strategic convergence without splitting the difference. Agent-Mediate's optional `FINAL_OFFER_DETERMINATION` stage adapts Farber FOA to multi-issue mandates.
- **Single-Text Mediated Hill-Climbing for Complex Contracts** — Mark Klein, Peyman Faratin, Hiroki Sayama & Yaneer Bar-Yam, *"Negotiating Complex Contracts"*, *Group Decision and Negotiation* 12(2), pp. 111–125 (2003): introduces a mediator that iteratively mutates a single working draft while observing only binary accept/reject votes from the parties, motivating our validated **Single-Text Mediator** baseline (`anac_bench.single_text.run_klein_single_text`).
- **Opponent Modeling in Automated Negotiation** — Tim Baarslag, Mark J. C. Hendrikx, Koen V. Hindriks & Catholijn M. Jonker, *"A Survey of Opponent Modeling Techniques in Automated Negotiation"*, *AAMAS 2016*, pp. 575–576 (and *Artificial Intelligence* 2016): formalizes frequency-based and Bayesian preference-estimation models from bid traces, underpinning our exploratory common-observer leakage diagnostic.

---

## 2. Disambiguation: Two Unrelated "MandateBench" Projects

Two independent 2026 projects share the name **MandateBench**. They evaluate different problems and must never be conflated:

| Project | Authors / Maintainer | Venue / Primary Source | Core Task | Relevance to `a2a-dispute-bench` |
|---|---|---|---|---|
| **MandateBench** (`Johnnyevans32/mandatebench`) | Evans Eburu | GitHub (`Johnnyevans32/mandatebench`, MIT), `mandatebench.xyz`, Zenodo `10.5281/zenodo.21411376` (verified from upstream `README.md`) | Single-agent **payment authorization faithfulness** under cryptographically signed spending mandates (AP2 / x402) and adversarial pressures; deterministic predicate checks + pre-`sign()` black-box monitorability (AUROC) | **Complementary, not comparable:** tests single-agent spending-mandate obedience before payment signing. Its violation rates are **not** comparable to bilateral dispute IR rates. |
| **MandateBench: What LLM Negotiators Say, Sign, and Believe** | Alicia Li (MIT) & Max Ryabinin (Together AI) | IAB @ NeurIPS 2026 Workshop (verified from primary OpenReview abstract `D6IWANr7xx`) | Bilateral **multi-issue LLM negotiation** across a literature-grounded design space with per-party utilities, computed walk-away values, checkable constraints, and exhaustively enumerated outcome spaces (`7` frontier models, `30,870` runs) | **Directly motivates structured dispute mediation:** models reach deals in `98%` of runs near the Pareto frontier, yet best-model deals average only the `71.1`th percentile; in "trap" cases, models sign deals worse than walk-away **`34.9%`** of the time; **`14.4%`** of transcripts contain made-up statements (`97.1%` admitted as tactical on probing), and adding an LLM representative induces frequent fabrication in the private briefing channel. |

---

## 3. Automated Negotiation Competitions & Human Bargaining Corpora

### 3.1 ANAC Automated Negotiation League (ANL) & NegMAS
- **Primary sources:** Official ANAC/ANL portal (`https://anac.cs.brown.edu/anl`, `2026cfp.pdf` dated 26 May 2026) and `negmas==0.18.0` (Yasser Mohammad et al., AGPL-3.0).
- **ANL 2026 setup:** Bilateral multi-issue Alternating Offers Protocol (`SAOMechanism`) under **genuine incomplete information** (opponent utility and reservation value hidden), scored by `opp_anl2026 = adv + tau_self / (tau_A + tau_B)` combining normalized advantage with relative Kendall's $\tau_b$ opponent-modeling / preference-concealing accuracy (verified in `2026cfp.pdf` §6 and `negmas/tournaments/neg/simple/cartesian.py` L2326–2364).
- **Methodological caveat disclosed in our benchmark:** ANL 2026 finalists were tuned for the combined `opp_anl2026` objective rather than pure advantage alone, and our frozen roster comprises 8 CPU-compatible incomplete-information agents (`6` ANL 2026 finalists plus pure-utility `MiCRO` and `Boulware`).

### 3.2 CaSiNo (Chawla et al., NAACL-HLT 2021)
- **Primary source:** Kushal Chawla, Jaysa Ramirez, Rene Clever, Gale Lucas, Jonathan May & Jonathan Gratch, *"CaSiNo: A Corpus of Campsite Negotiation Dialogues for Automatic Negotiation Systems"*, *NAACL-HLT 2021*, pp. 3167–3185 (`arXiv:2103.15721v2`, CC-BY-4.0 dataset `kushalchawla/CaSiNo`).
- **Verified participant incentive scheme (primary PDF, §2 *Data Collection*, p. 3170 & Fig. 3, p. 3182):**
  > *"The participants are rewarded a base amount of \$2 for their time (around 20 minutes). Further, they were incentivized with a performance-based bonus of 8.33 cents for every point that they are able to negotiate for. If a participant walks away, both parties get the amount corresponding to one high item or the equivalent of 5 points. The bonus is paid out immediately after the task to encourage participation."*
- **Verified corpus baseline (computed directly on released `casino.json`, 1,030 dialogues):** `1,005` `Accept-Deal` agreements (`97.6%`) and `25` `Walk-Away` non-deal dialogues (`0` ambiguous records), `0` IR violations, `36` unique ordered profiles (`30` integrative across `773` dialogues; `6` identical-priority distributive across `257` dialogues); **`100.0%`** of `248` identical-priority deals are Pareto-optimal vs **`56.7%`** of `757` integrative deals; mean joint points `37.95` vs `39.40` maximum on deals. *(Note: the paper reports 36 walk-aways in Fig. 5b, p. 3184; our parser finds 25 non-deal dialogues in the released 1,030. The discrepancy is unresolved and flagged.)*

---

## 4. LLM Negotiation & Economic-Game Benchmarks

### 4.1 AgenticPay (Liu et al., 2026)
- **Primary source:** Xianyang Liu, Shangding Gu, Fan Xu, Manxi Wu, Boyi Li, Jun Wang, Costas Spanos & Dawn Song, *"From Chats to Markets: AgenticPay for LLM-Powered Negotiation in Multi-Agent Commerce"* (`arXiv:2602.06008v2`, MIT repo `SAIL-Research-Lab/AgenticPay`, pinned commit `1ff4e1a2686eac6a07ff559df6d50329c6fd9f69`).
- **Task & scorer:** `160` tasks across `4` commerce domains (E-commerce, Food Delivery, Ride-hailing, Apartment Rental) and `8` market topologies. In contract mode (`Task1_basic_price_negotiation.py` L1034–1067), the agreement quality term `q_value = 4 * r_b * r_s` inside `GlobalScore` is a normalized Nash product (combined with deal bonuses, welfare weight, and `gamma^round` discounting). Even Gemini 3.1 Pro Preview reaches only `42.3/100` `GlobalScore` in the primary arXiv abstract.

### 4.2 TERMS-Bench (Zhang et al., 2026)
- **Primary source:** Erica Zhang, Fangzhao Zhang, Aneesh Pappu, Batu El, Jose Blanchet, Susan Athey, Jiashuo Liu & James Zou, *"TERMS-Bench: Diagnosing LLM Negotiation Agents Beyond Deal Rate"* (`arXiv:2605.13909v2`). Single-issue bilateral price negotiation against latent programmatic simulator policies across `13` frontier LLMs; shows deal rates saturate while surplus extraction, belief calibration, and compliance diverge.

### 4.3 NegotiationArena (Bianchi et al., 2024)
- **Primary source:** Federico Bianchi, Patrick John Chia, Mert Yuksekgonul, Jacopo Tagliabue, Dan Jurafsky & James Zou, *"How Well Can LLMs Negotiate? NegotiationArena Platform and Analysis"* (`arXiv:2402.05863v1`). Unmediated LLM dialogue games (ultimatum, trading, price bargaining) showing behavioral exploits and systematic irrationality.

### 4.4 GLEE (Shapira et al., 2024) & Multi-Agent Research Lab for GLEE (Agarwal & Sharma, 2026)
- **GLEE (primary arXiv abstract):** Eilam Shapira, Omer Madmon, Itamar Reinman, Samuel Joseph Amouyal, Roi Reichart & Moshe Tennenholtz, *"GLEE: A Unified Framework and Benchmark for Language-based Economic Environments"* (`arXiv:2410.05254v3`; repo `eilamshapira/GLEE` has no license, competition SDK is MIT). Two-player sequential language-based economic games (bargaining, negotiation, persuasion); cited as related work only because its canonical bargaining games are single-issue.
- **GLEE Research Lab (secondary NeurIPS workshop page summary):** Vihaan Agarwal & Pragun Sharma, *"A Multi-Agent Research Lab for GLEE"*, Interpreting Agent Behavior (IAB) Workshop @ NeurIPS 2026 (`https://neurips.cc/virtual/2026/173437`; figures of `111` hours and `247,057` rated completions are taken from the NeurIPS virtual page summary rather than a primary PDF). Identifies a **"decision gap"** where autonomous diagnostic checks existed without gating high-level decisions — directly motivating our artifact-derived binding code gates in `a2a_dispute_bench.analysis`.

### 4.5 PACT (ICLR 2027 Submission)
- **Primary source:** *"PACT: Emergent Institutions in Long-Horizon Multi-Agent Coding Systems"*, ICLR 2027 Conference Submission (verified from primary OpenReview abstract `LQglngOZq7`; double-blind anonymous authors). Audits `> 1,500` trajectories across `8` models contending for a shared execution resource under deadlines (`21`-category norm/strategy taxonomy).

---

## 5. Conversational & Legal-Dispute AI Mediation Benchmarks

Recent 2025–2026 benchmarks evaluate **conversational LLM mediators** managing human or simulated-human conflict trajectories; none evaluate deterministic, sealed-input, multi-issue A2A commercial dispute resolution with exact numeric utilities and cryptographic verification:
- **ProMediate** — Ziyi Liu, Bahar Sarrafzadeh, Pei Zhou, Longqi Yang, Jieyu Zhao & Ashish Sharma (`arXiv:2510.25224v3`, primary arXiv abstract): proactive socio-cognitive AI mediator testbed in multi-topic, multi-party dialogue (`+3.6` percentage points consensus change on `ProMediate-Hard`).
- **AgentMediation** — Junjie Chen, Haitao Li, Minghao Qin, Yujia Zhou, Yanxue Ren, Wuyue Wang, Yiqun Liu, Yueyue Wu & Qingyao Ai, *"Simulating Dispute Mediation with LLM-Based Agents for Legal Research"* (`arXiv:2509.06586v2`, primary arXiv abstract): LLM simulation of civil dispute mediation studying group polarization and surface-level consensus.
- **SoCRATES** — Taewon Yun, Hyeonseong Park, Jeonghwan Choi, Hayoon Park, Yeeun Choi & Hwanjun Song (`arXiv:2606.05563v1`, primary arXiv abstract): proactive LLM mediation across `8` conflict domains and `5` socio-cognitive axes (`0.82` human-expert alignment; strongest of `8` frontier LLMs closes `~1/3` of the unmediated consensus gap).
- **ProMediConv** — Zesheng Wei, Mengfan Li, Wenhao Liu, Yixin Zhang, Zilei Wang & Yang Deng (`arXiv:2609.11101v1`, primary arXiv abstract: `972` real-world legal mediation cases, `11` mediation strategies, `4` party behavior states, MAD [Mean Attribute Difference] metric; *Findings of EMNLP 2026* venue appearance noted via secondary ACL/search summary).
- **MediationBench** — Human Assisted Intelligence / HAI.AI (`mediationbench.com`; *all details — `62` development scenarios with unmediated controls and `0–100` composite HAI Score — are from a secondary project-site summary rather than a peer-reviewed preprint*).

---

## 6. Agent-to-Agent (A2A) Protocol Security Benchmarks

- **A2ASecBench** — Tianhao Li, Chuangxin Chu, Yujia Zheng, Bohan Zhang, Neil Zhenqiang Gong & Chaowei Xiao, *"A2ASecBench: A Protocol-Aware Security Benchmark for Agent-to-Agent Multi-Agent Systems"*, ICLR 2026 (OpenReview forum `LfdFnakqGJ`, repo `safo-lab/A2ASecBench`; *details verified via secondary ICLR/GitHub summary as the direct OpenReview API endpoint returned a bot challenge*): evaluates six protocol-layer security attacks (AgentCard Spoofing, Capability Cloaking, Cycle Overflow, Half-Open Task Flooding, Agent-Side Request Forgery, Artifact-Triggered Script Injection) rather than economic dispute settlement.


---

## 7. Abbreviations

| Abbreviation | Full Term |
|---|---|
| **A2A** | Agent-to-Agent. |
| **AAMAS** | International Conference on Autonomous Agents and Multiagent Systems. |
| **ACL / EMNLP / NAACL-HLT** | Association for Computational Linguistics / Empirical Methods in Natural Language Processing / North American Chapter of the ACL — Human Language Technologies. |
| **AGPL-3.0 / CC-BY-4.0 / MIT** | GNU Affero General Public Licence v3.0 / Creative Commons Attribution 4.0 / Massachusetts Institute of Technology Licence. |
| **AI / LLM** | Artificial Intelligence / Large Language Model. |
| **AM** | Agent-Mediate (`AM-Eq-Voluntary`, `AM-Eq-Determination`). |
| **ANAC / ANL** | Automated Negotiating Agents Competition / Automated Negotiation League. |
| **AP2 / x402** | Agent Payments Protocol / HTTP `402 Payment Required` open agent-payment protocol. |
| **API / SDK** | Application Programming Interface / Software Development Kit. |
| **AUROC** | Area Under the Receiver Operating Characteristic Curve. |
| **CaSiNo** | Campsite Negotiation dialogue corpus (Chawla et al., NAACL-HLT 2021). |
| **CPU** | Central Processing Unit. |
| **FOA** | Final-Offer Arbitration (Farber, 1980). |
| **GLEE** | Framework and Benchmark for Language-based Economic Environments (Shapira et al., 2024). |
| **H5** | Descriptive hypothesis measuring equilibrium deal-loss rate under strategic shading. |
| **HAI** | Human Assisted Intelligence (`MediationBench` composite score). |
| **IAB / NeurIPS** | Interpreting Agent Behavior Workshop / Conference on Neural Information Processing Systems. |
| **ICLR** | International Conference on Learning Representations. |
| **IR** | Individual Rationality (respecting a principal's walk-away reservation value). |
| **MAD** | Mean Attribute Difference (`ProMediConv` evaluation metric). |
| **NegMAS** | Negotiations Managed by Agent Simulations (Python negotiation library). |
| **PACT** | Emergent Institutions in Long-Horizon Multi-Agent Coding Systems (ICLR 2027 submission). |
| **PDF / XML** | Portable Document Format / Extensible Markup Language. |
| **pp.** | Pages (bibliographic citation range). |
| **SAIL-Research-Lab** | Upstream GitHub organization hosting `AgenticPay` (`SAIL-Research-Lab/AgenticPay`). |
| **SAO** | Stacked Alternating-Offers protocol (`SAOMechanism`). |
| **TERMS-Bench** | Testbed for Economic Reasoning in Multi-turn Strategy (Zhang et al., 2026). |
