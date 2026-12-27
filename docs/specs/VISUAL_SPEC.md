---
title: Visual learning and connections requirements
note_type: requirements
status: reference
created: 2026-12-26
updated: 2026-12-26
tags:
  - development
---
# ADDITIONAL MAJOR PRODUCT ENHANCEMENT — INTERACTIVE FINANCIAL INTELLIGENCE, CORPORATE RELATIONSHIP MAPPING AND VISUAL LEARNING

I have additional requirements that I want incorporated into Almanac alongside the previously provided financial education, explainability, valuation and Obsidian requirements.

These requirements build upon the existing product vision.

Preserve all completed work, current development progress, financial methodologies, storage limitations, resource constraints, established design language and previously approved functionality.

Do not restart the application.

Review the current implementation and determine which components can be reused, extended or consolidated.

Where functionality depends on future data integrations, create the appropriate architecture and schedule implementation within the existing development roadmap.

Avoid duplicating existing functionality.

# 1. NEW FOUNDATIONAL PRODUCT PHILOSOPHY

I am an extremely visual learner.

I understand complex relationships, financial concepts and economic developments significantly better when I can see them represented visually.

I want this principle incorporated throughout the entire application.

Almanac should become a platform where users can visually understand:

- How companies make money.
- How companies depend on one another.
- How money flows through industries.
- How economic events affect individual businesses.
- How financial statements relate to one another.
- How investment theses develop.
- How risks spread between companies.
- How market expectations affect valuations.
- How seemingly unrelated investments may share underlying risks.
- How financial metrics interact.
- How corporate decisions affect shareholder value.

Do not rely exclusively on tables, written explanations and numerical dashboards.

Where a visual representation communicates an idea more effectively, prioritize an interactive visualization accompanied by a concise written explanation.

The goal is to make complex financial research intellectually accessible through intuitive visual learning.

Every visualization must communicate something meaningful.

Avoid decorative charts that provide little analytical value.

Maintain the existing warm cream, ivory, muted green, charcoal, champagne and soft terracotta design system.

# 2. FLAGSHIP FEATURE — INTERACTIVE CORPORATE RELATIONSHIP WEB

Build a dedicated interactive financial relationship visualization.

Possible feature names:

- Connections
- The Network
- Market Map
- Ecosystem
- The Web
- Market Relationships

Select a name that fits Almanac's existing branding.

This should become one of the application's most important and visually distinctive features.

I want an actual interactive graphical network displayed inside the application.

A user should be able to select any supported company and visually explore its surrounding economic ecosystem.

Represent companies, industries, products, technologies, commodities, customers, suppliers and macroeconomic factors as interactive nodes.

Represent their relationships as labeled connections.

The visualization should be dynamic, navigable, searchable and expandable.

Do not substitute a static image, text-based hierarchy, Mermaid diagram or ordinary list for the production implementation.

Use a suitable interactive graph visualization library compatible with the existing technology stack.

Investigate lightweight options such as:

- React Flow.
- Cytoscape.js.
- D3.js.
- Sigma.js.
- Other appropriate graph visualization technologies.

Select the most suitable approach based on performance, maintainability, licensing, available storage, visual quality and ease of integration.

A dedicated graph database should not be required unless genuinely justified.

Investigate whether the existing database can handle relationships through appropriately indexed node and edge tables.

## REQUIRED INTERACTIONS

Users should be able to:

- Search for any supported company.
- Select a company as the center of the network.
- Zoom in and out.
- Pan across the visualization.
- Drag individual nodes.
- Expand individual connections.
- Collapse irrelevant branches.
- Change the central company.
- Filter relationship types.
- Filter industries.
- Filter direct and indirect relationships.
- Filter relationship confidence.
- Filter geographically where data permits.
- Highlight a particular company's dependencies.
- Trace a relationship between two companies.
- Save an interesting network configuration.
- Open a company's full research profile.
- Open supporting source documents.
- Open the corresponding Obsidian knowledge note.
- Export a visualization for personal research.

The initial visualization should remain clean and understandable.

Start with the most economically relevant direct connections.

Allow users to progressively reveal additional relationships.

Avoid displaying hundreds of overlapping nodes simultaneously.

Use intelligent clustering, filtering, progressive expansion and relevance ranking.

# 3. CORPORATE RELATIONSHIP TYPES

The network should support multiple distinct relationship categories.

These include:

- Supplier.
- Customer.
- Competitor.
- Strategic partner.
- Manufacturer.
- Distributor.
- Technology provider.
- Infrastructure provider.
- Licensing relationship.
- Parent company.
- Subsidiary.
- Publicly disclosed investment.
- Shared major customer.
- Shared major supplier.
- Shared commodity exposure.
- Shared geographic exposure.
- Shared macroeconomic sensitivity.
- Shared technological dependency.
- Industry peer.
- Potential beneficiary.
- Potential adverse exposure.
- Statistical price correlation.
- Regulatory dependency.
- Supply chain bottleneck.

Do not treat every connection as economically equivalent.

Distinguish direct commercial relationships from indirect thematic relationships.

Distinguish confirmed relationships from inferred relationships.

Distinguish statistical relationships from fundamental business relationships.

For every meaningful connection maintain:

- Relationship ID.
- Source entity.
- Target entity.
- Relationship type.
- Direction.
- Description.
- Economic significance.
- Direct or indirect relationship.
- Supporting evidence.
- Source URL.
- Date first observed.
- Date last verified.
- Relevant reporting period.
- Confidence classification.
- Quantified exposure where available.
- Whether the relationship remains active.
- Relevant limitations.

Never invent supplier relationships, customer identities or commercial agreements.

If a company discloses customer concentration without identifying the customer, preserve that uncertainty.

Do not assume the identity of an anonymous customer without sufficient evidence.

# 4. VISUAL DESIGN OF THE RELATIONSHIP WEB

Create an aesthetically exceptional visualization.

The network should feel sophisticated, responsive and approachable.

Use:

- Warm cream canvas.
- Soft ivory company cards.
- Dark charcoal typography.
- Subtle shadows.
- Fine relationship lines.
- Rounded nodes.
- Clean company names and ticker symbols.
- Tasteful corporate logos where permitted and available.
- Smooth transitions.
- Clear directional indicators.
- Restrained animation.
- Responsive spacing.

Suggested visual language:

CENTRAL COMPANY

A larger, visually prominent node with a forest-green border or background.

DIRECT COMMERCIAL RELATIONSHIPS

Solid connecting lines.

INDIRECT RELATIONSHIPS

Dashed connecting lines.

STATISTICAL CORRELATIONS

Distinct dotted or otherwise visually differentiated connections.

POTENTIAL POSITIVE IMPACT

Muted green highlighting.

POTENTIAL NEGATIVE IMPACT

Muted red or terracotta highlighting.

UNCERTAIN OR MIXED IMPACT

Muted gold or amber highlighting.

NEUTRAL RELATIONSHIPS

Subtle warm-gray connections.

Where relationship strength is quantitatively verified, line thickness may represent economic significance.

Never use line thickness to imply precise economic exposure when reliable quantitative information is unavailable.

Provide an accessible legend.

Use text, icons and patterns alongside color so the visualization remains understandable to users with color-vision deficiencies.

Provide a synchronized list or table alternative for accessibility.

The graph should be useful even on a smaller MacBook screen.

Include a full-screen exploration option.

# 5. INTERACTIVE RELATIONSHIP EXPLANATIONS

When a user clicks a connection between two companies, open a contextual explanation panel.

For example, when selecting a relationship involving NVIDIA and Micron, explain the verified relationship between the businesses, relevant products, financial implications and potential sources of uncertainty.

The explanation panel should contain:

- How are these companies connected?
- What does each company provide?
- Which company depends on the other?
- Why does the relationship exist?
- How important is the relationship?
- How could one company's performance affect the other?
- Is the relationship direct or indirect?
- Is the relationship confirmed or inferred?
- How much revenue is associated with the relationship, if disclosed?
- What could weaken the relationship?
- What could strengthen the relationship?
- What should an investor monitor?
- Which documents support this conclusion?

Provide a 10-second summary at the top.

Provide an expandable deeper explanation below.

Include relevant financial information, source documents and historical updates.

Make it possible to explore the relationship without leaving the main visualization.

# 6. EXAMPLE — AI AND SEMICONDUCTOR ECOSYSTEM

Use the AI infrastructure and semiconductor ecosystem as an initial demonstration of the relationship mapping capabilities.

Investigate companies and themes such as:

- NVIDIA.
- AMD.
- Intel.
- TSMC.
- Micron.
- SK hynix.
- Samsung Electronics.
- Broadcom.
- Qualcomm.
- Marvell.
- Arm.
- ASML.
- Applied Materials.
- Lam Research.
- KLA.
- Cisco.
- Arista Networks.
- Microsoft.
- Alphabet.
- Amazon.
- Meta.
- Oracle.
- Dell.
- Super Micro Computer.
- Vertiv.
- Eaton.
- Schneider Electric.
- Equinix.
- Digital Realty.

Investigate themes such as:

- AI accelerators.
- GPU manufacturing.
- Semiconductor fabrication.
- Advanced packaging.
- High-bandwidth memory.
- Optical networking.
- Ethernet networking.
- Data center infrastructure.
- Liquid cooling.
- Electricity generation.
- Electrical distribution.
- Cloud computing.
- AI training.
- AI inference.
- Enterprise AI adoption.
- Semiconductor manufacturing equipment.

Research legitimate publicly available evidence for each proposed connection.

Do not automatically connect every company in the same industry.

Support companies outside the initial US equity coverage as informational nodes where appropriate.

Do not imply that all securities are supported for financial analysis simply because they appear on the graph.

Use this ecosystem as a starting point for developing a reusable framework applicable to any industry.

# 7. MULTIPLE RELATIONSHIP VISUALIZATION MODES

Provide several complementary ways to understand company relationships.

NETWORK VIEW

An interactive free-form relationship graph showing multiple connection types.

SUPPLY CHAIN VIEW

A structured directional visualization showing:

Raw materials.
Component manufacturers.
Equipment providers.
Manufacturers.
Distributors.
Enterprise customers.
Consumers.

ECOSYSTEM VIEW

Group companies into relevant industries and economic functions.

DEPENDENCY VIEW

Highlight the companies, products, customers and macroeconomic conditions that a selected business depends on most.

CORRELATION VIEW

Show statistical relationships using available historical returns.

PORTFOLIO VIEW

Display relationships between companies actually owned by the user.

SHOCK SIMULATION VIEW

Highlight potential positive and negative consequences of hypothetical events.

Allow switching between these modes without rebuilding the entire research context.

Avoid implementing unnecessary duplicate systems.

Use a shared relationship data model where practical.

# 8. NEW FEATURE — CORRELATION VS. CAUSATION EXPLAINER

Create a feature that helps users understand the difference between companies moving together statistically and companies having an underlying economic relationship.

A user should be able to compare two companies.

For example:

- NVIDIA and Micron.
- Microsoft and NVIDIA.
- TSMC and ASML.
- Apple and a major supplier.
- Two competing semiconductor companies.
- Two different banks.
- Two companies exposed to oil prices.

Display historical return correlation across supported timeframes.

Consider:

- 30 trading days.
- 90 trading days.
- 180 trading days.
- One year.
- Three years.
- Five years.

Use properly aligned, corporate-action-adjusted return series.

Do not calculate misleading correlations using raw stock price levels.

Display:

- Correlation coefficient.
- Scatter plot.
- Rolling correlation chart.
- Historical comparison.
- Number of observations.
- Data freshness.
- Relevant limitations.

Explain the correlation coefficient in simple language.

For example:

"A correlation of 0.75 means these stocks have historically tended to move in the same direction. It does not mean that one company causes 75% of the other's price movements."

Investigate whether the observed relationship may be explained by:

- Shared industry exposure.
- Direct commercial relationships.
- Common customers.
- Shared inputs.
- Interest rates.
- Market-wide movement.
- Commodity prices.
- Investor sentiment.
- Common growth expectations.

Where sufficient data is available, investigate market-adjusted and sector-adjusted relationships.

Explain whether their relationship remains after accounting for broader market movements.

Show when correlations are unstable across different time periods.

Never claim that historical correlation proves causation.

# 9. NEW FEATURE — WHAT HAPPENS IF?

Build an interactive economic and corporate shock-propagation simulator.

Allow users to select an event and visually explore its potential consequences throughout the company relationship web.

Examples:

- TSMC experiences a manufacturing disruption.
- High-bandwidth memory prices increase.
- NVIDIA experiences unexpectedly strong demand.
- Major cloud companies reduce AI capital expenditures.
- A government introduces new semiconductor export restrictions.
- Interest rates increase.
- Interest rates decrease.
- Oil prices rise significantly.
- Electricity becomes more expensive.
- A company loses a major customer.
- A company announces a large acquisition.
- Consumer demand weakens.
- A major competitor releases a disruptive product.

When the user selects a scenario, highlight:

- Directly affected companies.
- Indirectly affected companies.
- Potential beneficiaries.
- Potentially disadvantaged companies.
- Suppliers.
- Customers.
- Competitors.
- Bottlenecks.
- Exposed portfolio holdings.

Provide a visual sequence explaining how each consequence could unfold.

Example:

Higher input costs
→ Increased manufacturing expenses
→ Lower gross margin
→ Lower operating income
→ Potential earnings pressure
→ Potential valuation implications.

For every affected company, explain:

- Why it is connected.
- How the event could influence its business.
- Which financial metrics could change.
- Whether the likely impact is positive, negative, mixed or uncertain.
- Whether the impact is direct or indirect.
- Whether the effect is likely temporary or structural.
- What could offset the effect.
- What data would be required to quantify it.

Where verified financial data permits, allow users to adjust shock magnitude and calculate hypothetical financial effects.

Do not convert uncertain relationships into fabricated stock price predictions.

Distinguish accounting-based scenarios from statistical estimates and qualitative interpretations.

Prevent double-counting when multiple propagation paths lead to the same company.

Avoid infinite circular relationships.

Display uncertainty prominently.

# 10. NEW FEATURE — FOLLOW THE MONEY

Build an interactive visual research tool that traces how economic activity and corporate spending can flow through an industry.

For example:

A major cloud provider announces increased capital expenditure.

Investigate how that expenditure may affect:

- Computing hardware.
- Semiconductor manufacturing.
- Memory suppliers.
- Networking infrastructure.
- Equipment manufacturers.
- Data center operators.
- Electrical infrastructure.
- Cooling systems.
- Energy providers.
- Construction companies.

Allow users to expand each layer.

For every company along the path, explain:

- What it provides.
- Why it may benefit.
- Whether the relationship is verified.
- How increased demand could translate into revenue.
- Whether increased revenue could translate into profit.
- Whether additional investment would be required.
- Whether the opportunity is material relative to the company's existing business.
- Whether the current valuation already reflects those expectations.

Consider using Sankey diagrams when reliable quantitative flow data exists.

When quantitative flow data is unavailable, use a qualitative relationship diagram with clearly labeled uncertainty.

Never fabricate financial flow amounts.

# 11. NEW FEATURE — HIDDEN PORTFOLIO EXPOSURE AND SAME BET CHECKER

Many investors believe that owning multiple stocks automatically creates diversification.

I want Almanac to help users understand when several apparently different investments depend on the same underlying economic outcome.

Create a portfolio overlap and hidden exposure analysis tool.

Analyze:

- Individual stock overlap.
- ETF holdings overlap.
- Sector concentration.
- Industry concentration.
- Major customer exposure.
- Supplier exposure.
- Geographic exposure.
- Interest rate sensitivity.
- Commodity sensitivity.
- Technology exposure.
- Factor exposure.
- Historical return correlation.
- Shared economic themes.

For example, a user might own:

- NVIDIA.
- Microsoft.
- Broadcom.
- An S&P 500 ETF.
- A Nasdaq-focused ETF.
- A semiconductor ETF.

The application should investigate whether these positions create greater effective exposure to AI infrastructure and technology companies than the user realizes.

Where authorized ETF holdings data is available, calculate look-through exposure.

Avoid double-counting.

Display:

- Effective company exposure.
- Direct holdings.
- Indirect ETF holdings.
- Concentration by theme.
- Largest overlapping positions.
- Top shared dependencies.
- Diversification limitations.

Provide interactive visualizations including:

- Overlap diagrams.
- Heatmaps.
- Network graphs.
- Sector allocation charts.
- Exposure breakdowns.
- Before-and-after portfolio comparisons.

Allow the user to simulate adding another investment.

Explain whether the proposed addition increases concentration, introduces new exposure or potentially improves diversification.

Do not automatically equate a low historical correlation with reliable diversification.

# 12. NEW FEATURE — SEC FILING CHANGE DETECTOR

Develop a filing comparison engine capable of analyzing changes between regulatory filings across reporting periods.

Prioritize:

- 10-K.
- 10-Q.
- 8-K.
- Proxy statements.
- Relevant amendments.
- Other appropriate public disclosures.

Compare equivalent sections, including:

- Risk factors.
- Management discussion and analysis.
- Liquidity and capital resources.
- Debt obligations.
- Customer concentration.
- Operating expenses.
- Revenue recognition.
- Legal proceedings.
- Business strategy.
- Capital expenditure.
- Contractual obligations.
- Supplier dependencies.

Display a visually intuitive comparison interface.

Include:

- Previous wording.
- Current wording.
- Added information.
- Removed information.
- Modified information.
- Significant numerical changes.
- Plain-English interpretation.
- Potential financial implications.
- Source links.
- Reporting periods.

Use restrained visual highlighting to identify meaningful additions, removals and changes.

Do not assume that every newly introduced sentence represents a newly emerging risk.

Distinguish:

- New economic developments.
- Updated disclosure requirements.
- Editorial revisions.
- Changes in reporting format.
- Repeated boilerplate.
- Material risk changes.

Avoid misleading comparisons between different reporting periods or non-equivalent filing sections.

Provide a concise response to:

"What changed in this filing that I should actually care about?"

Link meaningful changes to the relevant corporate relationship graph, investment thesis and Obsidian company profile.

# 13. NEW FEATURE — NEWS-TO-FINANCIAL-METRIC INTELLIGENCE

Every significant news development should be connected to its potential financial implications.

Create an interpretation system that identifies which financial or operational variables may be affected by a news event.

Possible categories include:

- Revenue.
- Sales volume.
- Pricing power.
- Gross margin.
- Operating margin.
- Capital expenditure.
- Inventory.
- Free cash flow.
- Debt.
- Interest expense.
- Customer retention.
- Market share.
- Regulatory exposure.
- Product demand.
- Supply chain.
- Competitive position.
- Share dilution.
- Valuation expectations.

For example:

NEWS EVENT

A company announces a new manufacturing facility.

POTENTIAL IMMEDIATE IMPACT

Higher capital expenditures and potential pressure on near-term free cash flow.

POTENTIAL MEDIUM-TERM IMPACT

Increased production capacity and operating expenses.

POTENTIAL LONG-TERM IMPACT

Higher revenue potential if sufficient demand materializes.

KEY UNCERTAINTY

Whether future demand will justify the investment.

Present these relationships visually.

Allow users to select a news article and see which financial statement line items may be affected.

Distinguish verified numerical effects from plausible future effects.

Allow users to open the relevant educational explanation for each affected financial metric.

Classify developments as:

- One-time event.
- Temporary disruption.
- Recurring development.
- Multi-quarter trend.
- Structural business change.
- Uncertain significance.

Update these classifications when subsequent evidence becomes available.

# 14. NEW FEATURE — FINANCIAL METRIC RED FLAGS AND GUARDRAILS

When users examine financial metrics or apply stock screening filters, proactively explain why apparently attractive numbers can sometimes be misleading.

Examples:

LOW P/E

A low P/E may indicate undervaluation, but it can also reflect declining earnings expectations or temporarily elevated profits.

HIGH REVENUE GROWTH

High revenue growth may result from acquisitions, unsustainable pricing or unprofitable expansion.

HIGH DIVIDEND YIELD

A high dividend yield may reflect a falling share price or an unsustainable distribution.

HIGH ROE

High return on equity may result from excessive financial leverage or a very small equity base.

LOW PRICE-TO-BOOK

A low price-to-book ratio may reflect deteriorating asset quality.

HIGH FREE CASH FLOW

An unusual increase in free cash flow may result from temporary changes in working capital.

LOW DEBT

A low-debt company may still face significant contractual obligations or deteriorating operating performance.

HIGH CASH BALANCE

A high cash balance should be assessed alongside debt, operating losses and future spending commitments.

CYCLICAL COMPANIES

Explain how peak earnings can make a cyclical company appear unusually cheap before a downturn.

When these conditions are supported by underlying data, display a contextual educational warning.

Avoid generic warnings that appear on every company.

Explain why the particular metric warrants investigation and which additional information should be examined.

# 15. NEW FEATURE — INVESTMENT THESIS AND ASSUMPTION CARDS

Build directly upon the existing investment thesis and journaling framework.

Allow users to create structured, visually intuitive investment thesis cards.

Each card should contain:

- Company.
- Date.
- Original market price.
- Investment thesis.
- Expected investment horizon.
- Key assumptions.
- Supporting evidence.
- Contradictory evidence.
- Important catalysts.
- Expected financial developments.
- Conditions that invalidate the thesis.
- Outstanding questions.

Allow users to record individual assumptions.

Examples:

- Data center revenue continues accelerating.
- Gross margins remain above a specified level.
- Management successfully reduces debt.
- A new product gains market share.
- Customer concentration decreases.
- Capital expenditure begins producing sufficient returns.

Where possible, connect measurable assumptions to underlying financial data.

After a new filing, earnings release or material development, evaluate each assumption.

Possible statuses:

- Supported.
- Partially supported.
- Contradicted.
- Too early to determine.
- Insufficient information.
- Requires review.

Provide a visual timeline showing how the thesis has evolved.

Do not overwrite the original assumptions.

Allow users to understand whether the investment thesis remains intact even when the stock price moves against them.

Likewise, explain when a rising stock price may conceal deteriorating fundamentals.

Connect these cards to the investment journal and Obsidian.

# 16. NEW FEATURE — QUESTION-BASED STOCK SCREENING

Develop an intelligent stock screener organized around investment questions and financial mental models.

In addition to traditional numerical filtering, allow users to explore categories such as:

- Which profitable companies are becoming cheaper?
- Which companies are growing without taking on excessive debt?
- Which companies generate the most cash relative to their valuation?
- Which businesses are improving their margins?
- Which companies have historically reinvested capital effectively?
- Which companies are recovering from temporary difficulties?
- Which companies have strong balance sheets?
- Which companies are unusually dependent on one customer?
- Which companies are benefiting from AI infrastructure spending?
- Which companies may be affected by declining interest rates?
- Which companies appear inexpensive because of cyclical earnings?
- Which companies are increasing revenue but losing profitability?
- Which businesses are improving financially before the stock price reflects it?

Create reusable screening recipes.

Potential recipes:

- Cash-Rich Compounders.
- Profitable Growth.
- Capital-Efficient Businesses.
- Improving Margins.
- Consistent Free Cash Flow.
- Low-Leverage Businesses.
- Potential Value Traps.
- Cyclical Recovery Candidates.
- Emerging Industry Beneficiaries.
- Improving Balance Sheets.
- High-Quality Businesses at Lower Historical Valuations.
- Earnings Growth Without Excessive Dilution.

For every recipe include:

- What it is looking for.
- Why an investor might use it.
- Exact financial filters.
- Why those filters were selected.
- What the screen may overlook.
- Potential false positives.
- Relevant sector limitations.
- Educational links.
- Available data coverage.

Allow users to modify the filters and see how the resulting company list changes.

Explain why each company qualifies.

Do not treat a screening result as an automatic investment recommendation.

# 17. NEW FEATURE — PAPER WATCHLIST, REGRET AND SURPRISE LOG

Create a feature that allows users to track companies they considered investing in without actually making a purchase.

Allow users to record:

- Date discovered.
- Price at discovery.
- Hypothetical investment amount.
- Original reasoning.
- Why they did not invest.
- Expected developments.
- Major concerns.
- Upcoming catalysts.
- Intended holding period.

Track subsequent performance across relevant timeframes.

Examples:

- One week.
- One month.
- Three months.
- Six months.
- One year.
- Original intended holding period.

Compare performance with appropriate benchmarks.

Account for stock splits, dividends and corporate actions where supported.

Provide retrospective questions:

- Was the original reasoning correct?
- What actually drove the subsequent price movement?
- What information was missed?
- Did the company perform differently from expectations?
- Was the decision reasonable given the information available at the time?
- Was the outcome primarily luck?
- Was avoiding the investment justified?
- Did the investment thesis improve after the original decision?

Avoid encouraging fear of missing out.

Do not automatically classify a missed gain as a bad decision.

Likewise, do not automatically classify a missed loss as a good decision.

Distinguish decision quality from investment outcome.

Include a dedicated Lessons Learned section.

Connect these insights to the user's Obsidian investment journal.

# 18. NEW FEATURE — INTERACTIVE FINANCIAL STATEMENT FLOW

Create a visual representation of how a business generates and uses money.

This should be another major educational feature.

Allow users to visually explore the relationship between:

- Revenue.
- Cost of revenue.
- Gross profit.
- Operating expenses.
- Operating income.
- Interest expenses.
- Taxes.
- Net income.
- Operating cash flow.
- Capital expenditures.
- Free cash flow.

Use appropriate financial waterfall charts, flow diagrams and interactive breakdowns.

For example, allow users to see what happens to every $100 of revenue a company generates.

Show:

- How much is spent producing the product.
- How much remains as gross profit.
- How much is spent on research and development.
- How much is spent on selling and administration.
- How much remains as operating income.
- How much is paid in interest and taxes.
- How much remains as net income.

Separately reconcile net income to cash flow through noncash adjustments, working capital changes and other relevant items.

Do not incorrectly represent free cash flow as a simple subdivision of accounting earnings.

Provide an interactive comparison across multiple years.

Allow users to identify where a company is improving or becoming less efficient.

Clicking any component should reveal:

- Definition.
- Calculation.
- Actual financial value.
- Historical change.
- Why it matters.
- Supporting financial statement.
- Related educational note.

Support sector-specific alternatives where conventional revenue-to-profit diagrams are unsuitable.

# 19. NEW FEATURE — VISUAL DRIVER TREE

Build an interactive financial driver tree explaining what determines a company's financial performance.

Example:

Revenue may depend on:

- Number of customers.
- Units sold.
- Average selling price.
- Subscription revenue.
- Customer retention.
- Geographic expansion.

Operating profit may depend on:

- Revenue.
- Gross margin.
- Labor expenses.
- Research and development.
- Operating leverage.

Estimated company value may depend on:

- Future cash generation.
- Growth.
- Profitability.
- Reinvestment.
- Discount rates.
- Terminal assumptions.

Allow users to expand individual drivers and see how each contributes to the larger financial outcome.

Where genuine operating data is available, use company-specific drivers.

Where operating data is unavailable, use clearly identified conceptual relationships.

Allow hypothetical adjustments to supported variables.

Visually show how a change in one assumption affects downstream financial outcomes.

Integrate this feature with existing valuation and sensitivity analysis.

# 20. NEW FEATURE — HISTORICAL EVENT REPLAY

Allow users to investigate how historical events affected companies and industries.

Potential examples include:

- Earnings surprises.
- Interest rate changes.
- Major product announcements.
- Regulatory decisions.
- Supply chain disruptions.
- Unexpected management changes.
- Commodity price shocks.
- Significant industry developments.

Display:

- Historical stock price.
- Relevant benchmark.
- Event timeline.
- Information available before the event.
- Information released during the event.
- Subsequent financial developments.
- Changes in market expectations.
- Related companies affected.

Allow users to move through the historical timeline.

Include an optional learning mode that conceals subsequent outcomes until the user chooses to reveal them.

Ask:

"What would you have expected to happen based on the information available at this point?"

Then reveal actual subsequent developments.

Explain the difference between hindsight and real-time investment decision-making.

Avoid implying that historical market reactions establish predictable future outcomes.

# 21. NEW FEATURE — WHY THESE TWO COMPANIES?

Allow users to select any two supported companies and investigate their relationship.

Example questions:

- How are NVIDIA and Micron connected?
- Why might Microsoft and NVIDIA move together?
- How does TSMC relate to Apple?
- Are two companies competitors or complementary businesses?
- Why do two apparently unrelated companies have similar stock performance?
- Are these two investments exposed to the same economic risks?

Display:

- Direct relationships.
- Indirect relationships.
- Shared customers.
- Shared suppliers.
- Shared industry themes.
- Shared macroeconomic sensitivities.
- Financial comparisons.
- Historical correlation.
- Key differences.
- Evidence supporting each connection.

Provide a visual path connecting the two companies.

Allow multiple meaningful paths when appropriate.

If no defensible connection exists, explicitly say so.

Do not invent relationships to complete a graph.

# 22. OBSIDIAN INTEGRATION

All significant features introduced in this enhancement should integrate with the upcoming M3B Obsidian functionality.

For each confirmed corporate relationship, create or update appropriate internal knowledge links.

For example:

[[NVIDIA]]
[[Micron]]
[[TSMC]]
[[High Bandwidth Memory]]
[[Semiconductor Manufacturing]]
[[AI Infrastructure]]
[[Data Center Capital Expenditure]]

The Obsidian knowledge base should capture:

- Why the relationship exists.
- What it means economically.
- Supporting evidence.
- Investment implications.
- Relevant financial metrics.
- Important changes over time.
- Related investment theses.
- Relevant educational concepts.

Create automatically maintained industry knowledge maps.

Preserve personal notes.

Create concise research briefs when meaningful relationships change.

Where appropriate, support exporting visualizations into Obsidian through lightweight SVG, PNG or compatible Mermaid representations.

Do not create redundant large images for every minor update.

Ensure that the interactive application and Obsidian knowledge base share the same underlying company relationships and explanatory content.

# 23. ADDITIONAL VISUAL LEARNING STANDARDS

Throughout Almanac, default to visual explanations whenever they improve understanding.

Examples:

Financial statement relationships:
Use waterfalls and appropriately constructed flow diagrams.

Company dependencies:
Use interactive relationship graphs.

Historical changes:
Use annotated line charts and timelines.

Portfolio overlap:
Use heatmaps and exposure charts.

Valuation assumptions:
Use interactive sliders and sensitivity heatmaps.

Investment theses:
Use assumption cards and timelines.

Profitability:
Use margin breakdowns and historical comparisons.

Options:
Use interactive payoff diagrams and time-decay curves.

Macroeconomic developments:
Use cause-and-effect diagrams.

Company comparisons:
Use aligned visual comparisons and clearly labeled charts.

Potential risk:
Use scenario comparisons and downside visualizations.

Every visualization must include:

- A descriptive title.
- A concise takeaway.
- Clear labels.
- Appropriate units.
- A data timestamp.
- An accessible legend where applicable.
- Source information.
- Relevant assumptions.
- A plain-English explanation.
- An explanation of important limitations.

Never rely solely on color.

Do not use unnecessarily complex visualizations when a simpler representation communicates the information more effectively.

Do not sacrifice accuracy to make a graph visually impressive.

# 24. ENGINEERING AND RESOURCE CONSTRAINTS

Preserve all existing project requirements.

Specifically:

- Local MacBook deployment.
- Existing incremental storage budget below 5 GB.
- Future external mechanical hard drive support.
- Zero additional paid API expenses.
- Efficient AI plan usage.
- Existing dashboard design language.
- Manual-only investment decisions and execution.
- Local-first privacy.
- Existing financial calculation integrity.
- Existing developmental milestones.

Do not download massive corporate relationship datasets unnecessarily.

Do not attempt to research every public company simultaneously.

Build the relationship network incrementally through:

- User searches.
- Watchlist activity.
- Existing portfolio holdings.
- Material corporate disclosures.
- High-priority research.
- Verified publicly available sources.

Cache verified relationships and update them selectively.

Implement a lightweight relationship model capable of operating without constant AI inference.

Separate deterministic relationship data from AI-generated research interpretation.

Avoid continuously running expensive machine learning models.

Prefer efficient local calculations, structured research templates and verified source records.

# 25. REQUIRED TESTING AND VALIDATION

Test the following:

- Corporate relationship accuracy.
- Relationship direction.
- Evidence attribution.
- Missing relationship information.
- Unverified commercial claims.
- Duplicate companies.
- Company ticker changes.
- Historical relationships that no longer apply.
- Circular dependencies.
- Multiple relationship paths.
- Statistical correlation accuracy.
- Misaligned trading dates.
- Corporate actions.
- Insufficient historical data.
- Missing ETF holdings.
- Overlapping portfolio exposures.
- Double-counting prevention.
- Shock simulation assumptions.
- Financial statement reconciliation.
- Filing comparison accuracy.
- Misleading filing differences.
- Graph performance.
- Graph readability.
- Accessibility.
- Small-screen usability.
- Data freshness.
- Obsidian link integrity.
- Preservation of personal notes.

Verify interactive visualizations through actual browser testing where available.

Inspect rendered interfaces at realistic MacBook resolutions.

Do not consider a visualization complete simply because its underlying component compiles.

Confirm that interactions work, labels are readable, nodes do not overlap excessively and explanations correspond to the underlying financial data.

# 26. IMPLEMENTATION AND PRIORITIZATION

I understand these are substantial additions.

Do not attempt to implement every feature simultaneously or unnecessarily delay all previously planned milestones.

First review the existing architecture and determine how these requirements should be incorporated.

Prioritize foundational components that will prevent expensive rework later.

Suggested priorities:

PRIORITY 1

- Shared financial education framework.
- Reusable contextual explanations.
- Financial metric guardrails.
- Corporate relationship data model.
- Source attribution.
- Basic interactive company relationship graph.
- Compatibility with upcoming Obsidian integration.

PRIORITY 2

- SEC filing comparison.
- News-to-financial-metric analysis.
- Investment thesis cards.
- Question-based screening.
- Financial statement visualizations.
- Company relationship exploration.

PRIORITY 3

- Portfolio overlap.
- Historical correlation analysis.
- Shock propagation scenarios.
- Follow the Money visualization.
- Financial driver trees.
- Historical event replay.
- Advanced relationship intelligence.

Modify these priorities when technically justified.

Before continuing, provide a concise summary of:

1. Which existing features already satisfy these requirements.
2. Which features can be extended.
3. Which foundational changes should happen before M3B.
4. Which features should be scheduled for later milestones.
5. Which features depend on unavailable data.
6. Which features can be implemented within the existing budget.

Update the existing project documentation and roadmap.

Preserve development checkpoints and existing Git history.

Do not require me to manually design the implementation architecture.

Do not repeat the entire original planning process.

Continue development intelligently with the existing approved project direction.

# 27. FINAL PRODUCT VISION

I want Almanac to make the financial world visually understandable.

I want someone to be able to open the application, search for a company they have heard about and discover:

- What the company does.
- How it makes money.
- Who it depends on.
- Who depends on it.
- What could affect its profitability.
- What other companies might benefit from its success.
- What other companies might suffer from its problems.
- How its financial statements connect.
- Why its market valuation is what it is.
- What the market expects from it.
- What could materially change the investment thesis.
- What financial concepts they need to understand.
- How it fits into the broader economy.

I want users to visually explore the relationships between businesses, financial markets, economic developments and investment decisions.

The application should reward curiosity.

Every company should become an entry point into a larger network of financial knowledge.

Every important financial metric should become an opportunity to understand the underlying economics.

Every important news development should become an opportunity to understand how businesses actually operate.

Every investment decision should become an opportunity to learn.

Build a product that helps users independently understand the financial world through evidence, interaction, visualization and thoughtful explanation.

Maintain the simplicity of the existing interface while progressively revealing the depth of the underlying research.

Think beyond conventional stock screeners.

Make Almanac an intelligent, interactive map of the financial world.
