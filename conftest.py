import os
import secrets
import tempfile


directory = tempfile.TemporaryDirectory()
os.environ.update(
    OPERATOR_TOKEN=secrets.token_hex(24),
    REVIEWER_TOKEN=secrets.token_hex(24),
    DEMO_SEED="1",
    MODEL="",
    DATABASE_URL=os.getenv(
        "TEST_DATABASE_URL", "sqlite:///" + directory.name + "/test.db"
    ),
)
