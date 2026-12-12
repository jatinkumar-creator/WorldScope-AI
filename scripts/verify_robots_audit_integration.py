
from io import BytesIO
from unittest.mock import patch

from worldscope.database.robots_audit_repository import (
    RobotsAuditRepository,
)
from worldscope.ingestion.robots_checker import RobotsChecker


def main():
    # 1. Initialize the real default SQLite repository
    repository = RobotsAuditRepository()

    # 2. Create a simulated robots.txt response
    response = BytesIO(
        b"User-agent: *\nAllow: /\n"
    )
    response.status = 200
    response.geturl = lambda: "https://example.com/robots.txt"

    # 3. Replace the network opener with our controlled response
    with patch(
        "worldscope.ingestion.robots_checker.build_opener"
    ) as mock_build_opener:

        mock_build_opener.return_value.open.return_value = response

        # 4. Connect RobotsChecker to SQLite
        checker = RobotsChecker(
            audit_repository=repository
        )

        # 5. Perform the robots.txt check
        decision = checker.check(
            website_url="https://example.com",
            target_url="https://example.com/news",
            source_id="integration-test-example",
        )

    # 6. Retrieve the saved audit history
    history = repository.get_audit_history(
        "integration-test-example"
    )

    # 7. Display results
    print("Allowed:", decision.allowed)
    print("Status:", decision.status)
    print("Audit record created:", decision.audit_record is not None)
    print("Records saved in SQLite:", len(history))

    if history:
        print("Saved source ID:", history[0]["source_id"])
        print("Saved HTTP status:", history[0]["http_status"])
        print("Saved robots URL:", history[0]["robots_url"])

    assert decision.allowed is True
    assert decision.audit_record is not None
    assert len(history) >= 1

    print("\nIntegration verification successful!")


if __name__ == "__main__":
    main()
