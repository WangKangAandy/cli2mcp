# Candidate venue: Software: Practice and Experience

**Author decision note, 2026-12-14.** Consider the *Experience Report* category; this is a candidate, not a venue selection or a submission. The journal explicitly includes completed system projects and experience evaluating software tools. The strongest fit is the concrete design trade-off (what moves from schema maintenance to command knowledge), with launch-failure and discovery cases useful to other implementers. The chief editorial risk is significance: only a small synthetic corpus and one client family were studied, and the current bibliography is concentrated in agent evaluation. The journal flags a lack of related work in software-systems journals as a possible mismatch. Review relevant systems work for intellectual relevance; do not append token citations. Its Short Communication category is another possibility for early results, not a shortcut to acceptance.

Sources: [scope and article categories](https://onlinelibrary.wiley.com/page/journal/1097024x/homepage/aims.htm); [journal author guidelines](https://onlinelibrary.wiley.com/page/journal/1097024x/homepage/forauthors.html). The cover letter should identify the scope topic. If this journal is selected, check its live instructions for formatting, author declarations and data policy, provide the real software/data URL and explain which private events are withheld. No claim of journal compliance or open-source licensing is implied by a local archive.

## Cover letter for the Experience Report category

Dear Editors,

Please consider “Publishing Remote CLI Capabilities to Connected Agents: Binding Executables and Usage Documents through MCP” as an Experience Report on practical techniques for software deployment and evaluation.

An analyst's clients may already be connected when a new command-line tool becomes necessary. Which parts of an upgrade must change on the server, and which changes can a client actually observe? To answer this question I evaluated two complete deployment workflows. In six paired blocks, validated static configuration and owner-approved dynamic binding both preserved the previous executable and document after a checksum fault. Both let two already-configured clients obtain correct business results. Dynamic binding avoided restarting the service but required a proposal and owner confirmation. The manuscript distinguishes the timing of these scripted operations from user effort and from wide-area download time.

The earlier invocation studies explain why readiness must also be checked at the client. Three of 360 trials failed before issuing a CLI call. In a separate HTTP case, client receipts and independently checked files allowed document delivery and task completion to be evaluated separately. The [versioned artifact](https://github.com/WangKangAandy/cli2mcp/tree/paper-review-2026-12-14) provides evaluation code and normalized records. The manuscript identifies the withheld raw events and discloses AI assistance.

Sincerely,

Wang Kang  
Independent Researcher, Hefei, China  
wangkang_andy@163.com
