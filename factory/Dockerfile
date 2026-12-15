# Opencode- factory image: Python 3.12 with git, pinned by digest so pull requests,
# main and the bots test against the same bytes. See apccs factory/README.md.
FROM python@sha256:d1f53c761efb83cc3c238a8ee02e85384c7482f2b282fcbc817e5a38e3d55cd7
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN python3 -c "import sys; assert sys.version_info[:2] == (3, 12)" && git --version
