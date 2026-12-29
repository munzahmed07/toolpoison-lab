import os
import secrets

with os.fdopen(os.open(".env", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as f:
    for name in ["OPERATOR_TOKEN", "REVIEWER_TOKEN", "POSTGRES_PASSWORD"]:
        print(name + "=" + secrets.token_hex(24), file=f)
print("Generated .env. Copy the relevant role token into the dashboard.")
