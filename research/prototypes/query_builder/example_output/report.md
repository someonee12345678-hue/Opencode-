# UCLRCDE search-term builder — prototype report

Generated: 2026-12-06

This is an AI-assisted search-term builder, not AI research and not a scraper. It reads made-up documents, writes each source's own query syntax, auto-searches only A2AJ, and gives normal browser links for the other sources.

## Rules used

| Source | Decision | Why | Link |
| --- | --- | --- | --- |
| A2AJ Canadian Legal Data API | automatic search allowed | Public search API, no key, 1,000 requests/hour and 5,000 requests/day per IP. Bulk work goes to HuggingFace. | https://api.a2aj.ca/docs |
| bccourts.ca judgment search | tap-to-search link only | No public API; POST/ASP.NET form with no GET shortcut. The Court blocks search-engine indexing and gives no permission for automated searches. | https://www.bccourts.ca/search_judgments.aspx |
| CanLII | tap-to-search link only; API not used | Terms prohibit systematic downloading, including by program. The API is read-only metadata and has no keyword-search endpoint. | https://www.canlii.org/en/info/terms.html |

## 1. Terms with source sentences

Every quote below is checked against the document text at the recorded offset. A term whose quote is not verbatim is not allowed through.

### parenting_time

Document title: [MADE-UP DOCUMENT — NOT A REAL CASE. NO REAL NAMES OR CASE FILES.]

- **August 18, 2023** (fact) — parenting_time, offset 219
  > The parties separated on August 18, 2023.
- **September 3, 2018** (fact) — parenting_time, offset 261
  > They have one child, Jamie Sample, born September 3, 2018.
- **school** (legal_term) — parenting_time, offset 320
  > Jamie is 7 years old and attends Cedar Grove Elementary School.
- **7 years** (fact) — parenting_time, offset 320
  > Jamie is 7 years old and attends Cedar Grove Elementary School.
- **7 years old** (fact) — parenting_time, offset 320
  > Jamie is 7 years old and attends Cedar Grove Elementary School.
- **decision-making responsibility** (issue) — parenting_time, offset 387
  > The applicant seeks parenting time under s. 40 of the Family Law Act, S.B.C. 2011, c. 25, and decision-making responsibility under s. 41.
- **parenting time** (issue) — parenting_time, offset 387
  > The applicant seeks parenting time under s. 40 of the Family Law Act, S.B.C. 2011, c. 25, and decision-making responsibility under s. 41.
- **Family Law Act** (statute) — parenting_time, offset 387
  > The applicant seeks parenting time under s. 40 of the Family Law Act, S.B.C. 2011, c. 25, and decision-making responsibility under s. 41.
- **s. 40** (statute) — parenting_time, offset 387
  > The applicant seeks parenting time under s. 40 of the Family Law Act, S.B.C. 2011, c. 25, and decision-making responsibility under s. 41.
- **s. 41** (statute) — parenting_time, offset 387
  > The applicant seeks parenting time under s. 40 of the Family Law Act, S.B.C. 2011, c. 25, and decision-making responsibility under s. 41.
- **access** (variant) — parenting_time, offset 387
  > The applicant seeks parenting time under s. 40 of the Family Law Act, S.B.C. 2011, c. 25, and decision-making responsibility under s. 41.
- **custody** (variant) — parenting_time, offset 387
  > The applicant seeks parenting time under s. 40 of the Family Law Act, S.B.C. 2011, c. 25, and decision-making responsibility under s. 41.
- **guardianship** (variant) — parenting_time, offset 387
  > The applicant seeks parenting time under s. 40 of the Family Law Act, S.B.C. 2011, c. 25, and decision-making responsibility under s. 41.
- **parenting schedule** (variant) — parenting_time, offset 387
  > The applicant seeks parenting time under s. 40 of the Family Law Act, S.B.C. 2011, c. 25, and decision-making responsibility under s. 41.
- **residential schedule** (variant) — parenting_time, offset 387
  > The applicant seeks parenting time under s. 40 of the Family Law Act, S.B.C. 2011, c. 25, and decision-making responsibility under s. 41.
- **time-sharing** (variant) — parenting_time, offset 387
  > The applicant seeks parenting time under s. 40 of the Family Law Act, S.B.C. 2011, c. 25, and decision-making responsibility under s. 41.
- **alternating weekends** (fact) — parenting_time, offset 528
  > The current schedule gives the respondent parenting time on alternating weekends from Friday after school to Monday morning, and every Wednesday for dinner.
- **family violence** (legal_term) — parenting_time, offset 688
  > The applicant alleges family violence, including pushing and shouting during an argument in 2022.
- **abuse** (variant) — parenting_time, offset 688
  > The applicant alleges family violence, including pushing and shouting during an argument in 2022.
- **domestic violence** (variant) — parenting_time, offset 688
  > The applicant alleges family violence, including pushing and shouting during an argument in 2022.
- **best interests of the child** (legal_term) — parenting_time, offset 867
  > The court must consider the best interests of the child under s. 37 of the Family Law Act, including family violence, the child's views, and the child's relationships with each parent.
- **s. 37** (statute) — parenting_time, offset 867
  > The court must consider the best interests of the child under s. 37 of the Family Law Act, including family violence, the child's views, and the child's relationships with each parent.
- **best interests** (variant) — parenting_time, offset 867
  > The court must consider the best interests of the child under s. 37 of the Family Law Act, including family violence, the child's views, and the child's relationships with each parent.
- **welfare of the child** (variant) — parenting_time, offset 867
  > The court must consider the best interests of the child under s. 37 of the Family Law Act, including family violence, the child's views, and the child's relationships with each parent.
- **extracurricular activities** (legal_term) — parenting_time, offset 1174
  > The parties disagree about school choice, medical appointments, and extracurricular activities.
- **medical appointments** (legal_term) — parenting_time, offset 1174
  > The parties disagree about school choice, medical appointments, and extracurricular activities.
- **communication** (legal_term) — parenting_time, offset 1270
  > They have poor communication and often argue at exchanges.
- **shared parenting** (legal_term) — parenting_time, offset 1332
  > The applicant proposes a shared parenting schedule of 2-2-3.
- **2-2-3** (fact) — parenting_time, offset 1332
  > The applicant proposes a shared parenting schedule of 2-2-3.
- **section 211 report** (legal_term) — parenting_time, offset 1456
  > The court ordered a section 211 report.
- **s. 211** (statute) — parenting_time, offset 1456
  > The court ordered a section 211 report.
- **mediation** (legal_term) — parenting_time, offset 1576
  > The parties attended mediation but reached only a partial agreement about school holidays.
- **parenting coordinator** (legal_term) — parenting_time, offset 1667
  > The court encourages them to use a parenting coordinator.
- **parenting coordination** (variant) — parenting_time, offset 1667
  > The court encourages them to use a parenting coordinator.
- **primary residence** (legal_term) — parenting_time, offset 1828
  > The respondent asks for primary residence and final decision-making responsibility.
- **primary home** (variant) — parenting_time, offset 1828
  > The respondent asks for primary residence and final decision-making responsibility.
### relocation

Document title: [MADE-UP DOCUMENT — NOT A REAL CASE. NO REAL NAMES OR CASE FILES.]

- **June 12, 2010** (fact) — relocation, offset 217
  > The parties married on June 12, 2010 and separated on March 14, 2022.
- **March 14, 2022** (fact) — relocation, offset 217
  > The parties married on June 12, 2010 and separated on March 14, 2022.
- **May 2, 2016** (fact) — relocation, offset 287
  > They have one child, Riley Sample, born May 2, 2016.
- **school** (legal_term) — relocation, offset 340
  > Riley is 10 years old and attends Cedar Grove Elementary School.
- **10 years** (fact) — relocation, offset 340
  > Riley is 10 years old and attends Cedar Grove Elementary School.
- **10 years old** (fact) — relocation, offset 340
  > Riley is 10 years old and attends Cedar Grove Elementary School.
- **relocation** (issue) — relocation, offset 408
  > Ms. Sample applies under s. 46 of the Family Law Act, S.B.C. 2011, c. 25 for an order permitting her to relocate with Riley from Victoria, British Columbia to Calgary, Alberta.
- **Family Law Act** (statute) — relocation, offset 408
  > Ms. Sample applies under s. 46 of the Family Law Act, S.B.C. 2011, c. 25 for an order permitting her to relocate with Riley from Victoria, British Columbia to Calgary, Alberta.
- **s. 46** (statute) — relocation, offset 408
  > Ms. Sample applies under s. 46 of the Family Law Act, S.B.C. 2011, c. 25 for an order permitting her to relocate with Riley from Victoria, British Columbia to Calgary, Alberta.
- **mobility** (variant) — relocation, offset 408
  > Ms. Sample applies under s. 46 of the Family Law Act, S.B.C. 2011, c. 25 for an order permitting her to relocate with Riley from Victoria, British Columbia to Calgary, Alberta.
- **move** (variant) — relocation, offset 408
  > Ms. Sample applies under s. 46 of the Family Law Act, S.B.C. 2011, c. 25 for an order permitting her to relocate with Riley from Victoria, British Columbia to Calgary, Alberta.
- **moving away** (variant) — relocation, offset 408
  > Ms. Sample applies under s. 46 of the Family Law Act, S.B.C. 2011, c. 25 for an order permitting her to relocate with Riley from Victoria, British Columbia to Calgary, Alberta.
- **relocat*** (variant) — relocation, offset 408
  > Ms. Sample applies under s. 46 of the Family Law Act, S.B.C. 2011, c. 25 for an order permitting her to relocate with Riley from Victoria, British Columbia to Calgary, Alberta.
- **1,000 km** (fact) — relocation, offset 585
  > The proposed move is approximately 1,000 km away.
- **income** (legal_term) — relocation, offset 638
  > Ms. Sample says she has accepted a job offer with an annual salary of $92,000 and has arranged housing in Calgary.
- **$92,000** (fact) — relocation, offset 638
  > Ms. Sample says she has accepted a job offer with an annual salary of $92,000 and has arranged housing in Calgary.
- **earnings** (variant) — relocation, offset 638
  > Ms. Sample says she has accepted a job offer with an annual salary of $92,000 and has arranged housing in Calgary.
- **salary** (variant) — relocation, offset 638
  > Ms. Sample says she has accepted a job offer with an annual salary of $92,000 and has arranged housing in Calgary.
- **parenting time** (issue) — relocation, offset 866
  > He says the move would disrupt Riley's schooling, friendships, and regular parenting time.
- **access** (variant) — relocation, offset 866
  > He says the move would disrupt Riley's schooling, friendships, and regular parenting time.
- **parenting schedule** (variant) — relocation, offset 866
  > He says the move would disrupt Riley's schooling, friendships, and regular parenting time.
- **residential schedule** (variant) — relocation, offset 866
  > He says the move would disrupt Riley's schooling, friendships, and regular parenting time.
- **time-sharing** (variant) — relocation, offset 866
  > He says the move would disrupt Riley's schooling, friendships, and regular parenting time.
- **alternating week** (fact) — relocation, offset 957
  > He proposes that Riley remain in Victoria and that the parties share parenting time on an alternating week schedule.
- **best interests of the child** (legal_term) — relocation, offset 1077
  > Section 46 of the Family Law Act requires the court to consider the best interests of the child, the reasons for the relocation, the impact on the child, and the parenting arrangement.
- **best interests** (variant) — relocation, offset 1077
  > Section 46 of the Family Law Act requires the court to consider the best interests of the child, the reasons for the relocation, the impact on the child, and the parenting arrangement.
- **welfare of the child** (variant) — relocation, offset 1077
  > Section 46 of the Family Law Act requires the court to consider the best interests of the child, the reasons for the relocation, the impact on the child, and the parenting arrangement.
- **medical appointments** (legal_term) — relocation, offset 1404
  > Mr. Sample has been involved in school pickups, medical appointments, and weekend activities.
- **primary caregiver** (legal_term) — relocation, offset 1498
  > Ms. Sample has been the primary caregiver during the week.
- **parenting plan** (legal_term) — relocation, offset 1560
  > The parties have a parenting plan that provides for parenting time every second weekend, Wednesday evening dinner, and alternating school holidays.
- **every second weekend** (fact) — relocation, offset 1560
  > The parties have a parenting plan that provides for parenting time every second weekend, Wednesday evening dinner, and alternating school holidays.
- **Wednesday evening dinner** (fact) — relocation, offset 1560
  > The parties have a parenting plan that provides for parenting time every second weekend, Wednesday evening dinner, and alternating school holidays.
- **standard of living** (legal_term) — relocation, offset 1767
  > Ms. Sample says the move would improve her household income and standard of living and allow her to spend more time with Riley.
- **family violence** (legal_term) — relocation, offset 2060
  > The court must also consider family violence, although no family violence has been alleged in this case.
- **abuse** (variant) — relocation, offset 2060
  > The court must also consider family violence, although no family violence has been alleged in this case.
- **domestic violence** (variant) — relocation, offset 2060
  > The court must also consider family violence, although no family violence has been alleged in this case.
- **mediation** (legal_term) — relocation, offset 2169
  > The parties attended mediation in 2023 but did not reach an agreement.
- **parenting coordinator** (legal_term) — relocation, offset 2240
  > The court encourages the parties to consider a parenting coordinator if the relocation is permitted.
- **parenting coordination** (variant) — relocation, offset 2240
  > The court encourages the parties to consider a parenting coordinator if the relocation is permitted.
- **child support** (issue) — relocation, offset 2345
  > The applicant seeks an order for relocation, a new parenting schedule, and a review of child support.
- **review** (legal_term) — relocation, offset 2345
  > The applicant seeks an order for relocation, a new parenting schedule, and a review of child support.
- **child maintenance** (variant) — relocation, offset 2345
  > The applicant seeks an order for relocation, a new parenting schedule, and a review of child support.
- **support guidelines** (variant) — relocation, offset 2345
  > The applicant seeks an order for relocation, a new parenting schedule, and a review of child support.
### spousal_support

Document title: [MADE-UP DOCUMENT — NOT A REAL CASE. NO REAL NAMES OR CASE FILES.]

- **January 9, 2023** (fact) — spousal_support, offset 215
  > The parties married on July 5, 2008 and separated on January 9, 2023.
- **July 5, 2008** (fact) — spousal_support, offset 215
  > The parties married on July 5, 2008 and separated on January 9, 2023.
- **spousal support** (issue) — spousal_support, offset 327
  > The applicant seeks spousal support under s. 15.2 of the Divorce Act, R.S.C. 1985, c. 3 (2nd Supp.), and s. 160 of the Family Law Act, S.B.C. 2011, c. 25.
- **Divorce Act** (statute) — spousal_support, offset 327
  > The applicant seeks spousal support under s. 15.2 of the Divorce Act, R.S.C. 1985, c. 3 (2nd Supp.), and s. 160 of the Family Law Act, S.B.C. 2011, c. 25.
- **Family Law Act** (statute) — spousal_support, offset 327
  > The applicant seeks spousal support under s. 15.2 of the Divorce Act, R.S.C. 1985, c. 3 (2nd Supp.), and s. 160 of the Family Law Act, S.B.C. 2011, c. 25.
- **s. 15.2** (statute) — spousal_support, offset 327
  > The applicant seeks spousal support under s. 15.2 of the Divorce Act, R.S.C. 1985, c. 3 (2nd Supp.), and s. 160 of the Family Law Act, S.B.C. 2011, c. 25.
- **s. 160** (statute) — spousal_support, offset 327
  > The applicant seeks spousal support under s. 15.2 of the Divorce Act, R.S.C. 1985, c. 3 (2nd Supp.), and s. 160 of the Family Law Act, S.B.C. 2011, c. 25.
- **alimony** (variant) — spousal_support, offset 327
  > The applicant seeks spousal support under s. 15.2 of the Divorce Act, R.S.C. 1985, c. 3 (2nd Supp.), and s. 160 of the Family Law Act, S.B.C. 2011, c. 25.
- **maintenance** (variant) — spousal_support, offset 327
  > The applicant seeks spousal support under s. 15.2 of the Divorce Act, R.S.C. 1985, c. 3 (2nd Supp.), and s. 160 of the Family Law Act, S.B.C. 2011, c. 25.
- **income** (legal_term) — spousal_support, offset 485
  > During the 15-year marriage, the respondent worked as an engineer with an annual income of $145,000.
- **$145,000** (fact) — spousal_support, offset 485
  > During the 15-year marriage, the respondent worked as an engineer with an annual income of $145,000.
- **earnings** (variant) — spousal_support, offset 485
  > During the 15-year marriage, the respondent worked as an engineer with an annual income of $145,000.
- **salary** (variant) — spousal_support, offset 485
  > During the 15-year marriage, the respondent worked as an engineer with an annual income of $145,000.
- **$28,000** (fact) — spousal_support, offset 586
  > The applicant worked part-time and earned $28,000 per year while caring for the children.
- **compensatory support** (legal_term) — spousal_support, offset 679
  > The applicant says the marriage resulted in a career sacrifice and seeks compensatory support.
- **standard of living** (legal_term) — spousal_support, offset 774
  > The applicant also says she needs support to meet her needs and maintain a reasonable standard of living.
- **Spousal Support Advisory Guidelines** (statute) — spousal_support, offset 982
  > The respondent relies on the Spousal Support Advisory Guidelines.
- **$650,000** (fact) — spousal_support, offset 1051
  > The parties own a home in Victoria with equity of approximately $650,000.
- **retirement savings** (legal_term) — spousal_support, offset 1125
  > They have retirement savings and a family vehicle.
- **disability** (legal_term) — spousal_support, offset 1179
  > The applicant says she has a disability that limits full-time work.
- **financial consequences** (legal_term) — spousal_support, offset 1306
  > The court must consider the length of the marriage, the roles of the parties, the financial consequences of the marriage breakdown, and any undue hardship.
- **length of the marriage** (legal_term) — spousal_support, offset 1306
  > The court must consider the length of the marriage, the roles of the parties, the financial consequences of the marriage breakdown, and any undue hardship.
- **undue hardship** (legal_term) — spousal_support, offset 1306
  > The court must consider the length of the marriage, the roles of the parties, the financial consequences of the marriage breakdown, and any undue hardship.
- **hardship** (variant) — spousal_support, offset 1306
  > The court must consider the length of the marriage, the roles of the parties, the financial consequences of the marriage breakdown, and any undue hardship.
- **child support** (issue) — spousal_support, offset 1465
  > The applicant seeks $4,200 per month in spousal support and child support under the Federal Child Support Guidelines, SOR/97-175.
- **Federal Child Support Guidelines** (statute) — spousal_support, offset 1465
  > The applicant seeks $4,200 per month in spousal support and child support under the Federal Child Support Guidelines, SOR/97-175.
- **$4,200** (fact) — spousal_support, offset 1465
  > The applicant seeks $4,200 per month in spousal support and child support under the Federal Child Support Guidelines, SOR/97-175.
- **child maintenance** (variant) — spousal_support, offset 1465
  > The applicant seeks $4,200 per month in spousal support and child support under the Federal Child Support Guidelines, SOR/97-175.
- **support guidelines** (variant) — spousal_support, offset 1465
  > The applicant seeks $4,200 per month in spousal support and child support under the Federal Child Support Guidelines, SOR/97-175.
- **mediation** (legal_term) — spousal_support, offset 1726
  > The parties attended mediation in 2024.
- **imputing income** (legal_term) — spousal_support, offset 1823
  > The court will consider whether a needs-based or compensatory support award is appropriate, and whether income should be imputed to either party.
- **needs-based support** (legal_term) — spousal_support, offset 1823
  > The court will consider whether a needs-based or compensatory support award is appropriate, and whether income should be imputed to either party.

## 2. Queries (broad to narrow)

| Rank | Source | Narrowness | Mode | Label | Query / A2AJ fields |
| --- | --- | --- | --- | --- | --- |
| 1 | a2aj | 1 | auto | broad issue + variants | `("decision-making responsibility" OR access OR mobility)  [search_type=full_text, doc_type=cases, size=10, search_language=en, sort_results=default, dataset=BCCA,BCSC,SCC]` |
| 2 | bccourts | 1 | tap | broad issue + variants | `"decision-making responsibility" OR access OR mobility` |
| 3 | canlii | 1 | tap | broad issue + variants | `("decision-making responsibility" OR access OR mobility)` |
| 4 | a2aj | 2 | auto | issue + legal term | `"decision-making responsibility" AND school  [search_type=full_text, doc_type=cases, size=10, search_language=en, sort_results=default, dataset=BCCA,BCSC,SCC]` |
| 5 | bccourts | 2 | tap | issue + legal term | `"decision-making responsibility" AND school` |
| 6 | canlii | 2 | tap | issue + legal term | `"decision-making responsibility" AND school` |
| 7 | a2aj | 3 | auto | same-sentence proximity | `"decision-making responsibility" NEAR/5 school  [search_type=full_text, doc_type=cases, size=10, search_language=en, sort_results=default, dataset=BCCA,BCSC,SCC]` |
| 8 | bccourts | 3 | tap | same-sentence proximity | `"decision-making responsibility" w/5 school` |
| 9 | canlii | 3 | tap | same-sentence proximity | `"decision-making responsibility" /s school` |
| 10 | a2aj | 4 | auto | second issue + second legal term | `relocation AND income  [search_type=full_text, doc_type=cases, size=10, search_language=en, sort_results=default, dataset=BCCA,BCSC,SCC]` |
| 11 | bccourts | 4 | tap | second issue + second legal term | `relocation AND income` |
| 12 | canlii | 4 | tap | second issue + second legal term | `relocation AND income` |
| 13 | a2aj | 5 | auto | statute + issue | `"Family Law Act" AND "decision-making responsibility"  [search_type=full_text, doc_type=cases, size=10, search_language=en, sort_results=default, dataset=BCCA,BCSC]` |
| 14 | bccourts | 5 | tap | statute + issue | `"Family Law Act" AND "decision-making responsibility"` |
| 15 | canlii | 5 | tap | statute + issue | `"Family Law Act" AND "decision-making responsibility"` |
| 16 | a2aj | 6 | auto | section + issue | `"s. 46" AND "decision-making responsibility"  [search_type=full_text, doc_type=cases, size=10, search_language=en, sort_results=default, dataset=BCCA,BCSC]` |
| 17 | bccourts | 6 | tap | section + issue | `"s. 46" AND "decision-making responsibility"` |
| 18 | canlii | 6 | tap | section + issue | `"s. 46" AND "decision-making responsibility"` |
| 19 | a2aj | 7 | auto | two legal terms | `school AND income  [search_type=full_text, doc_type=cases, size=10, search_language=en, sort_results=default, dataset=BCCA,BCSC, start_date=2015-01-01]` |
| 20 | bccourts | 7 | tap | two legal terms | `school AND income` |
| 21 | canlii | 7 | tap | two legal terms | `school AND income` |
| 22 | a2aj | 8 | auto | two issues | `relocation AND "spousal support"  [search_type=full_text, doc_type=cases, size=10, search_language=en, sort_results=default, dataset=BCCA,BCSC, start_date=2015-01-01]` |
| 23 | bccourts | 8 | tap | two issues | `relocation AND "spousal support"` |
| 24 | canlii | 8 | tap | two issues | `relocation AND "spousal support"` |
| 25 | a2aj | 9 | auto | issue + legal term, exclude a variant | `"decision-making responsibility" AND school NOT access  [search_type=full_text, doc_type=cases, size=10, search_language=en, sort_results=default, dataset=BCCA,BCSC, start_date=2015-01-01]` |
| 26 | bccourts | 9 | tap | issue + legal term, exclude a variant | `"decision-making responsibility" AND school AND NOT access` |
| 27 | canlii | 9 | tap | issue + legal term, exclude a variant | `"decision-making responsibility" AND school NOT access` |
| 28 | a2aj | 10 | auto | three-term narrow query | `"decision-making responsibility" AND school AND "spousal support"  [search_type=full_text, doc_type=cases, size=10, search_language=en, sort_results=default, dataset=BCCA,BCSC, start_date=2015-01-01]` |
| 29 | bccourts | 10 | tap | three-term narrow query | `"decision-making responsibility" AND school AND "spousal support"` |
| 30 | canlii | 10 | tap | three-term narrow query | `"decision-making responsibility" AND school AND "spousal support"` |
| 31 | a2aj | 11 | auto | statute + legal + issue | `"Family Law Act" AND school AND "decision-making responsibility"  [search_type=full_text, doc_type=cases, size=10, search_language=en, sort_results=default, dataset=BCCA,BCSC, start_date=2015-01-01]` |
| 32 | bccourts | 11 | tap | statute + legal + issue | `"Family Law Act" AND school AND "decision-making responsibility"` |
| 33 | canlii | 11 | tap | statute + legal + issue | `"Family Law Act" AND school AND "decision-making responsibility"` |
| 34 | a2aj | 12 | auto | fact + issue | `"August 18, 2023" AND "decision-making responsibility"  [search_type=full_text, doc_type=cases, size=10, search_language=en, sort_results=default, dataset=BCCA,BCSC, start_date=2015-01-01]` |
| 35 | bccourts | 12 | tap | fact + issue | `"August 18, 2023" AND "decision-making responsibility"` |
| 36 | canlii | 12 | tap | fact + issue | `"August 18, 2023" AND "decision-making responsibility"` |

## 3. Kept results

- **2024 BCCA 7** — BCCA, 2024-01-19. Sample v. Sample
  - Query: #19 (a2aj)
  - Reason: kept: BCCA; 2024; family law; matched income
  - Snippet: spousal support, income, and undue hardship
  - Link: https://example.invalid/fake-bcca-support
- **2023 BCCA 101** — BCCA, 2023-04-14. Sample v. Sample
  - Query: #10 (a2aj)
  - Reason: kept: BCCA; 2023; family law; matched relocation
  - Snippet: relocation, parenting time, and the best interests of the child
  - Link: https://example.invalid/fake-bcca-relocation
- **2023 BCSC 9** — BCSC, 2023-01-10. Sample v. Sample
  - Query: #4 (a2aj)
  - Reason: kept: BCSC; 2023; family law; matched decision-making responsibility
  - Snippet: family violence and decision-making responsibility
  - Link: https://example.invalid/fake-bcsc-violence
- **2022 BCSC 202** — BCSC, 2022-09-01. Sample v. Sample
  - Query: #10 (a2aj)
  - Reason: kept: BCSC; 2022; family law; matched relocation
  - Snippet: relocation and a new parenting time schedule
  - Link: https://example.invalid/fake-bcsc-relocation

## 4. Dropped results

The dropped list is deliberately shown so the cut is visible.

| Query | Citation | Court | Date | Title | Reason |
| --- | --- | --- | --- | --- | --- |
| 1 | 2009 BCSC 44 | BCSC | 2009-03-20 | Sample v. Sample | dropped: no query term matched |
| 1 | 2024 BCSC 88 | BCSC | 2024-05-06 | R. v. Sample | dropped: no family-law topic in title or snippet |
| 1 | 2024 SCC 3 | SCC | 2024-02-02 | Sample v. Sample | dropped: no query term matched |
| 13 | 2021 ONCA 33 | ONCA | 2021-02-11 | Sample v. Sample | dropped: non-BC court (ONCA) |

## 5. Tap-to-search links

One tap opens a normal search page in the browser. These sources are not called by the runner.

- **bccourts** — [`"decision-making responsibility" OR access OR mobility`](https://www.bccourts.ca/search_judgments.aspx?court=0)
  - One tap opens the judgment search page. Paste the query into Full Text; the site has no GET shortcut for an automatic search.
  - Paste into **Full Text**: `"decision-making responsibility" OR access OR mobility`
- **canlii** — [`("decision-making responsibility" OR access OR mobility)`](https://www.canlii.org/en/#search/type=decision&text=%28%22decision-making%20responsibility%22%20OR%20access%20OR%20mobility%29)
  - One tap opens a normal CanLII case search in the browser.
- **bccourts** — [`"decision-making responsibility" AND school`](https://www.bccourts.ca/search_judgments.aspx?court=0)
  - One tap opens the judgment search page. Paste the query into Full Text; the site has no GET shortcut for an automatic search.
  - Paste into **Full Text**: `"decision-making responsibility" AND school`
- **canlii** — [`"decision-making responsibility" AND school`](https://www.canlii.org/en/#search/type=decision&text=%22decision-making%20responsibility%22%20AND%20school)
  - One tap opens a normal CanLII case search in the browser.
- **bccourts** — [`"decision-making responsibility" w/5 school`](https://www.bccourts.ca/search_judgments.aspx?court=0)
  - One tap opens the judgment search page. Paste the query into Full Text; the site has no GET shortcut for an automatic search.
  - Paste into **Full Text**: `"decision-making responsibility" w/5 school`
- **canlii** — [`"decision-making responsibility" /s school`](https://www.canlii.org/en/#search/type=decision&text=%22decision-making%20responsibility%22%20%2Fs%20school)
  - One tap opens a normal CanLII case search in the browser.
- **bccourts** — [`relocation AND income`](https://www.bccourts.ca/search_judgments.aspx?court=0)
  - One tap opens the judgment search page. Paste the query into Full Text; the site has no GET shortcut for an automatic search.
  - Paste into **Full Text**: `relocation AND income`
- **canlii** — [`relocation AND income`](https://www.canlii.org/en/#search/type=decision&text=relocation%20AND%20income)
  - One tap opens a normal CanLII case search in the browser.
- **bccourts** — [`"Family Law Act" AND "decision-making responsibility"`](https://www.bccourts.ca/search_judgments.aspx?court=0)
  - One tap opens the judgment search page. Paste the query into Full Text; the site has no GET shortcut for an automatic search.
  - Paste into **Full Text**: `"Family Law Act" AND "decision-making responsibility"`
- **canlii** — [`"Family Law Act" AND "decision-making responsibility"`](https://www.canlii.org/en/#search/type=decision&text=%22Family%20Law%20Act%22%20AND%20%22decision-making%20responsibility%22)
  - One tap opens a normal CanLII case search in the browser.
- **bccourts** — [`"s. 46" AND "decision-making responsibility"`](https://www.bccourts.ca/search_judgments.aspx?court=0)
  - One tap opens the judgment search page. Paste the query into Full Text; the site has no GET shortcut for an automatic search.
  - Paste into **Full Text**: `"s. 46" AND "decision-making responsibility"`
- **canlii** — [`"s. 46" AND "decision-making responsibility"`](https://www.canlii.org/en/#search/type=decision&text=%22s.%2046%22%20AND%20%22decision-making%20responsibility%22)
  - One tap opens a normal CanLII case search in the browser.
- **bccourts** — [`school AND income`](https://www.bccourts.ca/search_judgments.aspx?court=0)
  - One tap opens the judgment search page. Paste the query into Full Text; the site has no GET shortcut for an automatic search.
  - Paste into **Full Text**: `school AND income`
- **canlii** — [`school AND income`](https://www.canlii.org/en/#search/type=decision&text=school%20AND%20income)
  - One tap opens a normal CanLII case search in the browser.
- **bccourts** — [`relocation AND "spousal support"`](https://www.bccourts.ca/search_judgments.aspx?court=0)
  - One tap opens the judgment search page. Paste the query into Full Text; the site has no GET shortcut for an automatic search.
  - Paste into **Full Text**: `relocation AND "spousal support"`
- **canlii** — [`relocation AND "spousal support"`](https://www.canlii.org/en/#search/type=decision&text=relocation%20AND%20%22spousal%20support%22)
  - One tap opens a normal CanLII case search in the browser.
- **bccourts** — [`"decision-making responsibility" AND school AND NOT access`](https://www.bccourts.ca/search_judgments.aspx?court=0)
  - One tap opens the judgment search page. Paste the query into Full Text; the site has no GET shortcut for an automatic search.
  - Paste into **Full Text**: `"decision-making responsibility" AND school AND NOT access`
- **canlii** — [`"decision-making responsibility" AND school NOT access`](https://www.canlii.org/en/#search/type=decision&text=%22decision-making%20responsibility%22%20AND%20school%20NOT%20access)
  - One tap opens a normal CanLII case search in the browser.
- **bccourts** — [`"decision-making responsibility" AND school AND "spousal support"`](https://www.bccourts.ca/search_judgments.aspx?court=0)
  - One tap opens the judgment search page. Paste the query into Full Text; the site has no GET shortcut for an automatic search.
  - Paste into **Full Text**: `"decision-making responsibility" AND school AND "spousal support"`
- **canlii** — [`"decision-making responsibility" AND school AND "spousal support"`](https://www.canlii.org/en/#search/type=decision&text=%22decision-making%20responsibility%22%20AND%20school%20AND%20%22spousal%20support%22)
  - One tap opens a normal CanLII case search in the browser.
- **bccourts** — [`"Family Law Act" AND school AND "decision-making responsibility"`](https://www.bccourts.ca/search_judgments.aspx?court=0)
  - One tap opens the judgment search page. Paste the query into Full Text; the site has no GET shortcut for an automatic search.
  - Paste into **Full Text**: `"Family Law Act" AND school AND "decision-making responsibility"`
- **canlii** — [`"Family Law Act" AND school AND "decision-making responsibility"`](https://www.canlii.org/en/#search/type=decision&text=%22Family%20Law%20Act%22%20AND%20school%20AND%20%22decision-making%20responsibility%22)
  - One tap opens a normal CanLII case search in the browser.
- **bccourts** — [`"August 18, 2023" AND "decision-making responsibility"`](https://www.bccourts.ca/search_judgments.aspx?court=0)
  - One tap opens the judgment search page. Paste the query into Full Text; the site has no GET shortcut for an automatic search.
  - Paste into **Full Text**: `"August 18, 2023" AND "decision-making responsibility"`
- **canlii** — [`"August 18, 2023" AND "decision-making responsibility"`](https://www.canlii.org/en/#search/type=decision&text=%22August%2018%2C%202023%22%20AND%20%22decision-making%20responsibility%22)
  - One tap opens a normal CanLII case search in the browser.

## 6. Automatic A2AJ runs

| Rank | Query | Status | Results |
| --- | --- | --- | --- |
| 1 | `("decision-making responsibility" OR access OR mobility)` | 200 | 4 |
| 4 | `"decision-making responsibility" AND school` | 200 | 4 |
| 7 | `"decision-making responsibility" NEAR/5 school` | 200 | 4 |
| 10 | `relocation AND income` | 200 | 4 |
| 13 | `"Family Law Act" AND "decision-making responsibility"` | 200 | 4 |
| 16 | `"s. 46" AND "decision-making responsibility"` | 200 | 4 |
| 19 | `school AND income` | 200 | 4 |
| 22 | `relocation AND "spousal support"` | 200 | 4 |
| 25 | `"decision-making responsibility" AND school NOT access` | 200 | 4 |
| 28 | `"decision-making responsibility" AND school AND "spousal support"` | 200 | 4 |
| 31 | `"Family Law Act" AND school AND "decision-making responsibility"` | 200 | 4 |
| 34 | `"August 18, 2023" AND "decision-making responsibility"` | 200 | 4 |

## Notes

- Source rules and quotes: `RULES.md` in this directory.
- The prototype sends no request to CanLII or bccourts.ca.
- A2AJ results are metadata, citation, snippet and URL only.
- No real case file is included; all three documents are invented.
