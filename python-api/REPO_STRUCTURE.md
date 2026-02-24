python-api/
├── Makefile
├── README.md
├── REPO_STRUCTURE.md
├── integrations
│   └── openrouter
│       ├── __init__.py
│       ├── client.py
│       ├── exceptions.py
│       └── models.py
├── main.py
├── pyproject.toml
├── pytest.ini
├── railway.json
├── src
│   ├── api
│   │   ├── auth
│   │   │   ├── router.py
│   │   │   └── schemas.py
│   │   └── llm
│   │       ├── consumer.py
│   │       ├── exceptions.py
│   │       ├── router.py
│   │       └── schemas.py
│   ├── config
│   │   ├── base.py
│   │   ├── dependency_injection
│   │   │   └── container.py
│   │   ├── development.py
│   │   ├── production.py
│   │   └── staging.py
│   ├── core
│   │   └── llm
│   │       ├── consumer.py
│   │       ├── interface.py
│   │       └── schemas.py
│   ├── infrastructure
│   │   ├── cache
│   │   │   └── base.py
│   │   ├── db
│   │   │   ├── base.py
│   │   │   └── models
│   │   │       └── auth.py
│   │   ├── middleware
│   │   │   └── base.py
│   │   ├── repositories
│   │   │   └── base.py
│   │   └── services
│   │       └── llm.py
│   └── utils
│       └── logger.py
├── tests
│   ├── __init__.py
│   ├── conftest.py
│   ├── e2e
│   └── unit
│       ├── __init__.py
│       ├── core
│       │   └── llm
│       │       └── test_consumer.py
│       ├── integrations
│       │   └── openrouter
│       │       └── test_openrouter_client.py
│       └── src
│           ├── cache
│           └── services
│               └── test_openrouter_llm_service.py
└── uv.lock