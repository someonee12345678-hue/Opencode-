"""Error codes for the case-law engine.

Every failure the pipeline can hit has a code so a report says what went
wrong instead of showing a traceback. `UC` stands for UCLRCDE.
"""


class PipelineError(Exception):
    """An error with a code the report can show."""

    def __init__(self, code, message):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


UC_U1 = "UC-U1"   # the scenario is longer than the engine accepts
UC_M1 = "UC-M1"   # every rung of the escalation ladder failed
UC_S1 = "UC-S1"   # an A2AJ search or fetch failed
UC_S2 = "UC-S2"   # the search-request cap was reached
UC_J1 = "UC-J1"   # a judgment could not be fetched or read
UC_Q1 = "UC-Q1"   # a quote was not found word for word in the judgment
UC_C1 = "UC-C1"   # the critic found claims the quotes do not support
UC_P1 = "UC-P1"   # a model answer could not be read as JSON
UC_T1 = "UC-T1"   # the run's time budget ran out before a model call
