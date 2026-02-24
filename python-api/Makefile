.PHONY: test lint format clean

# Run unit tests with pytest
test:
	@echo "🔍 Running tests..."
	uv run pytest -v

# Lint Python code using flake8
lint:
	@echo "🧹 Running flake8 linter..."
	flake8 integrations --max-line-length=500

# Format code using black
format:
	@echo "🎨 Formatting code with black..."
	black integrations

# Clean cache and temporary files
clean:
	@echo "🧼 Cleaning up temporary files..."
	find . -type d -name "__pycache__" -exec rm -r {} +
	find . -type f \( -name "*.pyc" -o -name "*.pyo" \) -delete
	rm -rf .pytest_cache .mypy_cache .ruff_cache