# Made-up cases for #786

Invented people. Test material, not checked by a lawyer, not advice.

Question: When can a parent get a parenting order changed in British Columbia?

- Cases: 10; exact words found on the page: 10
- Model: gemini-3.6-flash; tokens: 22,422
- source 3 not used: HTTP 403, or the words aren't there

```json
{
 "cases": [
  {
   "kind": "PAIR A",
   "pair": "Medical Needs Change",
   "facts": "Arthur and Beatrice have a final court order respecting parenting arrangements for their daughter Chloe. Since the order was made, Chloe developed a severe health condition requiring specialized medical care and daily treatments. Arthur applies to the court to change the final parenting order to accommodate Chloe's medical care schedule. Beatrice opposes changing the order.",
   "changed_fact": "",
   "law": "Family Law Act, section 47",
   "order": "FINAL",
   "answer": "YES",
   "reason": "The court may change a final order respecting parenting arrangements if there has been a change in the needs or circumstances of the child since the order was made.",
   "mistake": "Thinking a final order respecting parenting arrangements can never be changed once issued.",
   "source": 1,
   "place": "47",
   "words": "there has been a change in the needs or circumstances of the child",
   "id": "C1",
   "words_found": true,
   "link": "https://www.bclaws.gov.bc.ca/civix/document/id/lc/statreg/11025_04"
  },
  {
   "kind": "PAIR B",
   "pair": "Medical Needs Change",
   "facts": "Arthur and Beatrice have a final court order respecting parenting arrangements for their daughter Chloe. Arthur applies to the court to change the final parenting order simply because he wants more weekend time. There has been no change whatsoever in Chloe's needs or circumstances, nor in the circumstances of any other person, since the order was made. Beatrice opposes changing the order.",
   "changed_fact": "There has been no change whatsoever in Chloe's needs or circumstances, nor in the circumstances of any other person, since the order was made.",
   "law": "Family Law Act, section 47",
   "order": "FINAL",
   "answer": "NO",
   "reason": "A court may only change an order respecting parenting arrangements if satisfied that there has been a change in the needs or circumstances of the child or another person since the order was made.",
   "mistake": "Believing a parent can get a final parenting order changed without showing any change in needs or circumstances.",
   "source": 1,
   "place": "47",
   "words": "there has been a change in the needs or circumstances of the child",
   "id": "C2",
   "words_found": true,
   "link": "https://www.bclaws.gov.bc.ca/civix/document/id/lc/statreg/11025_04"
  },
  {
   "kind": "PAIR A",
   "pair": "New Substantial Evidence",
   "facts": "David and Elena obtained a temporary interim order respecting parenting time for their son Felix. Two months later, David discovers substantial school records and psychological evaluations that were not available when the interim order was made. David applies to change the interim parenting order based on this newly available evidence. Elena argues the court cannot modify a temporary order before trial.",
   "changed_fact": "",
   "law": "Family Law Act, section 216(3)",
   "order": "TEMPORARY",
   "answer": "YES",
   "reason": "A court may change an interim order if evidence of a substantial nature that was not available at the time the interim order was made has become available.",
   "mistake": "Thinking an interim parenting order cannot be changed prior to a full trial even when new substantial evidence comes to light.",
   "source": 2,
   "place": "216(3)(b)",
   "words": "evidence of a substantial nature that was not available",
   "id": "C3",
   "words_found": true,
   "link": "https://www.bclaws.gov.bc.ca/civix/document/id/lc/statreg/11025_10"
  },
  {
   "kind": "PAIR B",
   "pair": "New Substantial Evidence",
   "facts": "David and Elena obtained a temporary interim order respecting parenting time for their son Felix. Two months later, David applies to change the interim parenting order without presenting any new evidence. No change in circumstances has occurred, and no evidence of a substantial nature that was unavailable before has become available. Elena opposes the application.",
   "changed_fact": "No change in circumstances has occurred and no new evidence of a substantial nature has become available.",
   "law": "Family Law Act, section 216(3)",
   "order": "TEMPORARY",
   "answer": "NO",
   "reason": "To change an interim order, the applicant must show a change in circumstances or that evidence of a substantial nature not available when the order was made has become available.",
   "mistake": "Assuming an interim parenting order can be changed at any time without demonstrating a change in circumstances or new substantial evidence.",
   "source": 2,
   "place": "216(3)",
   "words": "evidence of a substantial nature that was not available",
   "id": "C4",
   "words_found": true,
   "link": "https://www.bclaws.gov.bc.ca/civix/document/id/lc/statreg/11025_10"
  },
  {
   "kind": "TRAP",
   "pair": "",
   "facts": "George and Hannah were in Provincial Court, where George applied to change a final Provincial Court parenting order. The Provincial Court heard the application and explicitly refused to change the order. George then applies to the Supreme Court under section 194(4) asking it to change the Provincial Court order, without filing an appeal under section 233. Hannah argues the Supreme Court has no authority to change it under section 194.",
   "changed_fact": "",
   "law": "Family Law Act, section 194(6)",
   "order": "FINAL",
   "answer": "NO",
   "reason": "Section 194(6) specifies that nothing in section 194 authorizes the Supreme Court to change a Provincial Court order if the Provincial Court has already refused to change that order, except on appeal under section 233.",
   "mistake": "Thinking section 194(4) allows the Supreme Court to override a Provincial Court's refusal to change an order outside of an appeal.",
   "source": 2,
   "place": "194(6)",
   "words": "if the Provincial Court has refused to change, suspend or terminate the order",
   "id": "C5",
   "words_found": true,
   "link": "https://www.bclaws.gov.bc.ca/civix/document/id/lc/statreg/11025_10"
  },
  {
   "kind": "TRAP",
   "pair": "",
   "facts": "Ian and Julia received a temporary interim parenting order from the Provincial Court. Ian is unhappy with the temporary parenting schedule set by the interim order. Ian files an appeal in the Supreme Court under section 233 seeking to set aside the Provincial Court's interim order. Julia asks the Supreme Court to dismiss the appeal as unauthorized.",
   "changed_fact": "",
   "law": "Family Law Act, section 233(1)",
   "order": "TEMPORARY",
   "answer": "NO",
   "reason": "Section 233(1) allows appeals to the Supreme Court from Provincial Court orders under the Act, but explicitly excludes interim orders.",
   "mistake": "Assuming that all orders made by the Provincial Court, including interim orders, can be appealed to the Supreme Court under section 233.",
   "source": 2,
   "place": "233(1)",
   "words": "except an interim order",
   "id": "C6",
   "words_found": true,
   "link": "https://www.bclaws.gov.bc.ca/civix/document/id/lc/statreg/11025_10"
  },
  {
   "kind": "TRAP",
   "pair": "",
   "facts": "Kevin and Laura separated and established an informal parenting arrangement for their daughter Maya, which became part of her routine. No court order or agreement respecting parenting arrangements has ever applied. Kevin wants to alter the routine unilaterally and applies to court claiming he is entitled to change a parenting order under section 47. Laura objects that section 47 does not apply to an informal arrangement.",
   "changed_fact": "",
   "law": "Family Law Act, section 48(1)",
   "order": "NONE",
   "answer": "NO",
   "reason": "Section 47 applies to changing an existing court order, whereas section 48 governs informal arrangements where no order or agreement applies.",
   "mistake": "Confusing the standard for changing a formal court order under section 47 with the rules governing informal parenting arrangements under section 48.",
   "source": 1,
   "place": "48(1)(a)",
   "words": "no agreement or order respecting parenting arrangements applies",
   "id": "C7",
   "words_found": true,
   "link": "https://www.bclaws.gov.bc.ca/civix/document/id/lc/statreg/11025_04"
  },
  {
   "kind": "TRAP",
   "pair": "",
   "facts": "Mark and Nina have a final parenting order. Mark files an application to permanently change the final parenting order under section 47. While that main application is pending, Mark applies under section 217 for an interim order granting him temporary relief before the main application is heard. Mark shows that a change in circumstances occurred, but fails to show that the hardship to him of denying interim relief outweighs the hardship to Nina of granting it. Nina requests denial of interim relief.",
   "changed_fact": "",
   "law": "Family Law Act, section 217",
   "order": "FINAL",
   "answer": "NO",
   "reason": "Under section 217, an interim order before changing a final order requires both a change in circumstances and that the hardship of denying interim relief outweighs the hardship of granting it.",
   "mistake": "Believing that showing a change in circumstances alone is sufficient to get an interim order changing parenting arrangements before the main variation hearing.",
   "source": 2,
   "place": "217(b)",
   "words": "hardship to a party of denying interim relief",
   "id": "C8",
   "words_found": true,
   "link": "https://www.bclaws.gov.bc.ca/civix/document/id/lc/statreg/11025_10"
  },
  {
   "kind": "CLOSE CALL",
   "pair": "",
   "facts": "Oscar and Paula have a final parenting order regarding their son Quentin. Oscar moves to a neighboring town twenty minutes away and changes jobs to work night shifts, which he claims is a change in circumstances under section 47. Oscar applies to change the parenting order to adjust weekday parenting time. Paula claims that a minor move and schedule tweak do not constitute a sufficient change in the needs or circumstances of the child.",
   "changed_fact": "",
   "law": "Family Law Act, section 47",
   "order": "FINAL",
   "answer": "DEPENDS",
   "reason": "Whether a parent's relocation and schedule change amounts to a change in the needs or circumstances of the child depends on how the court evaluates the impact on the child's best interests under section 37.",
   "mistake": "Assuming any change in a parent's personal routine automatically qualifies as a change in the needs or circumstances of the child under section 47.",
   "source": 1,
   "place": "47",
   "words": "there has been a change in the needs or circumstances of the child",
   "id": "C9",
   "words_found": true,
   "link": "https://www.bclaws.gov.bc.ca/civix/document/id/lc/statreg/11025_04"
  },
  {
   "kind": "CLOSE CALL",
   "pair": "",
   "facts": "Rachel and Sam have a temporary interim parenting order for their child Tara. Rachel applies under section 216(3) to change the interim order, submitting a letter from Tara's teacher noting recent changes in classroom behavior. Rachel argues this letter is evidence of a substantial nature that was not previously available. Sam contends that a teacher's informal note is routine and not of a substantial nature.",
   "changed_fact": "",
   "law": "Family Law Act, section 216(3)(b)",
   "order": "TEMPORARY",
   "answer": "DEPENDS",
   "reason": "It depends on whether the court determines that the teacher's letter rises to the level of evidence of a substantial nature that was not available when the interim order was made.",
   "mistake": "Assuming that any new document or note submitted by a parent automatically meets the threshold of being evidence of a substantial nature under section 216(3)(b).",
   "source": 2,
   "place": "216(3)(b)",
   "words": "evidence of a substantial nature that was not available",
   "id": "C10",
   "words_found": true,
   "link": "https://www.bclaws.gov.bc.ca/civix/document/id/lc/statreg/11025_10"
  }
 ],
 "not_covered": [
  "The specific threshold or definition for what constitutes evidence of a substantial nature under section 216(3)(b).",
  "Specific geographic distance limits defining when a guardian's change of residence constitutes a change in circumstances of the child under section 47.",
  "Procedural requirements for filing variation applications under the Supreme Court Family Rules or Provincial Court Family Rules."
 ]
}
```
