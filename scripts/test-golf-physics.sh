#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
"${CXX:-c++}" -std=c++17 -O2 -Wall -Wextra -Werror -Iunreal/Source/AIGolfer tests/golf_physics_test.cpp -o "$tmp/golf-test"
"$tmp/golf-test"
"${CXX:-c++}" -std=c++17 -O2 -Wall -Wextra -Werror -Iunreal/Source/AIGolfer tests/golf_round_test.cpp -o "$tmp/golf-round-test"
"$tmp/golf-round-test"
"${CXX:-c++}" -std=c++17 -O2 -Wall -Wextra -Werror -Iunreal/Source/AIGolfer tests/golf_putting_test.cpp -o "$tmp/golf-putting-test"
"$tmp/golf-putting-test"
"${CXX:-c++}" -std=c++17 -O2 -Wall -Wextra -Werror -Iunreal/Source/AIGolfer tests/golf_season_test.cpp -o "$tmp/golf-season-test"
"$tmp/golf-season-test"
"${CXX:-c++}" -std=c++17 -O2 -Wall -Wextra -Werror -Iunreal/Source/AIGolfer tests/golf_shot_sound_test.cpp -o "$tmp/golf-shot-sound-test"
"$tmp/golf-shot-sound-test"
"${CXX:-c++}" -std=c++17 -O2 -Wall -Wextra -Werror -Iunreal/Source/AIGolfer tests/golf_broadcast_test.cpp -o "$tmp/golf-broadcast-test"
"$tmp/golf-broadcast-test"
"${CXX:-c++}" -std=c++17 -O2 -Wall -Wextra -Werror -Iunreal/Source/AIGolfer tests/golf_full_round_test.cpp -o "$tmp/golf-full-round-test"
"$tmp/golf-full-round-test"
