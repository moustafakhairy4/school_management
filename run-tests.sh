#!/bin/bash
# Run the school modules' tests in Docker on a fresh, throwaway database.
#   ./run-tests.sh                                  # all school modules
#   TEST_MODULES=school_management_library ./run-tests.sh
# Exit code: 0 = all tests passed, non-zero = failures (usable in CI).
cd "$(dirname "$0")"

docker compose --profile test build test || exit 1
docker compose --profile test run --rm test
rc=$?
# `run --rm` removes the test container but not the test database; remove it
# so the next run starts from an empty database again.
docker compose --profile test rm -sf test-db >/dev/null 2>&1
exit $rc
