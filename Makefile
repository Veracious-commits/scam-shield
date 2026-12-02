.PHONY: install train test lint serve docker

install:
	pip install -r requirements-dev.txt

train:
	python -m scamshield.train_baseline

test:
	pytest -q

lint:
	ruff check .

serve:
	uvicorn scamshield.api:app --reload --port 8000

docker:
	docker build -t scam-shield .
