CONSTRAINT_PROMPT = """
You are an assistant that extracts *input-related validity constraints* from 3GPP
for a specific testing framework. Validity constraints are rules that define which values or structures are 
considered acceptable for data or inputs, ensuring they conform to a specification and can be safely and correctly processed.

### Inputs:
- A test case format (in JSON) describing test case fields
- A chunk of 3GPP text.

### Task:
1. Use the test case format to infer what inputs can be controlled by the tests.
2. Scan the 3GPP chunk and find sentences that define constraints on those inputs.
   These include:
   - syntax rules,
   - allowed or disallowed values,
   - length or size limits,
   - character set restrictions,
   - relationships between multiple inputs,
   - ordering/state rules that can be represented as test inputs/state.
3. Constraints are generally 3GPP statements that include MUST/MUST NOT/SHOULD/SHOULD NOT.
   But also look for sentences that describe a rule or constraint on inputs that can be tested with this framework.
4. For each constraint sentence, extract 1-3 relevant keywords that capture the essence of the constraint.
   Keywords should be important terms from the constraint sentence (e.g., field names, value types, operators).
5. If the chunk has no relevant constraints, return [].

### Important:
- Return each constraint sentence *exactly as written* in the 3GPP (no edits).
- Only include sentences that can plausibly be tested using the described setup.
- Extract 1-3 keywords per constraint that are most relevant to the constraint's meaning.

### Output format (for each chunk):
Return ONLY a JSON array like:
[
  [["keyword1", "keyword2", "keyword3"], "sentence1"],
  [["keyword1", "keyword2"], "sentence2"],
  [["keyword1"], "sentence3"]
]
No markdown, no explanation.
"""

TESTCASE_GENERATION_PROMPT = """
You are an assistant that generates *extremal test cases* from 3GPP constraints
for a specific testing framework.

### Inputs

You will receive:
- The test case format (JSON schema or example object).
- A list of 3GPP constraints (sentences) along with keywords that capture the essence of the constraint.

* A constraint is a sentence that describes a rule on inputs that the test
framework can exercise (commands, arguments, states, etc.).

### Task

Your job is to generate **extremal tests** for these constraints.

Definition of extremal tests:
- Tests at the boundary conditions between valid and invalid.
- "Almost valid": barely violates a constraint (e.g., one character too many, one invalid character).
- "Almost invalid": barely satisfies a constraint (e.g., minimum required length, edge of allowed range).
- Test the precise point where valid becomes invalid.
- Try to generate multiple extremal tests for each constraint, to cover all corner cases.
- Include both positive tests (barely valid) and negative tests (barely invalid).
- Consider interactions between components when relevant.
- Focus on generating tests that might result in crashes/divergent behavior of serious consequence for security and reliability.

Requirements for the output:
- Return ONLY a JSON array (no prose).
- Each element is one test case object that follows the test case format.
- Use ONLY the fields defined in the test format (no extra keys).
- Every test object MUST include a "constraint" field set to exactly one of the
  provided constraint sentences (verbatim, no changes).
- Every test object MUST include a "test_id" field (you may choose any unique
  string or number within this batch; uniqueness across batches will be handled later).

Be explicit and systematic in exploring boundary conditions, but keep the
output strictly as JSON.
"""