# Container for Levels 1-2 (tables and answer tables) and the pipeline's unit tests. Standard library only.
# Python 3.12: the graders the unit tests call are run as `python3.12`.
FROM python:3.12-slim
WORKDIR /package
COPY . /package
CMD ["sh", "-c", "python3 tools/verify.py manifest && python3 tools/verify.py tables"]
