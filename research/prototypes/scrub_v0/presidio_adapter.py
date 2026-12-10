"""Optional offline recognizers. The core works without these dependencies."""

_analyzer = None
_available = None


def available():
    global _available
    if _available is None:
        try:
            _initialize()
        except Exception:
            _available = False
        else:
            _available = True
    return _available


def _initialize():
    from presidio_analyzer import AnalyzerEngine
    from presidio_analyzer.nlp_engine import SpacyNlpEngine
    import spacy

    global _analyzer
    # Load only from the device. Presidio's default loader can download a model.
    model = spacy.load("en_core_web_lg")
    engine = SpacyNlpEngine(models=[{"lang_code": "en", "model_name": "en_core_web_lg"}])
    engine.nlp = {"en": model}
    _analyzer = AnalyzerEngine(nlp_engine=engine, supported_languages=["en"])


def analyze(text):
    if not available():
        return []
    results = _analyzer.analyze(
        text=text, language="en",
        entities=["PERSON", "LOCATION", "EMAIL_ADDRESS", "PHONE_NUMBER"],
    )
    return [(item.start, item.end, item.entity_type) for item in results]
