# shellcheck shell=bash
# junit.sh: records shell test cases and writes them as JUnit XML (instrumentum template, req 90c0e5; docs/MIGRATION.md §3.3).
# Use: copy to the project, then `source test/junit.sh` from the shell test helper. Call
#   junit_case NAME MS [fail|skip MESSAGE]   once per case (MS: milliseconds; no STATUS means pass)
#   junit_write FILE SUITE                   once at the end of the suite
# `instrumentum run-tests --junit FILE` judges the file. Bash builtins and printf only; meant to be sourced, not run.

_JUNIT_NAMES=()
_JUNIT_MS=()
_JUNIT_STATUS=()
_JUNIT_MSG=()

# _junit_escape STRING: prints STRING escaped for XML attributes and text ('&' first).
# [fn:715fc5] xml-text.format: escapes a text for XML attributes and content, ampersand first
#   type: report · importance: low · effects: none · distinct_from: - · verification: tests/test_junit.py · requirement: 90c0e5
_junit_escape() {
  local s=$1
  local amp='&amp;' lt='&lt;' gt='&gt;' quot='&quot;' apos='&apos;' less='<' more='>'
  s=${s//&/"$amp"}
  s=${s//"$less"/"$lt"}
  s=${s//"$more"/"$gt"}
  s=${s//\"/"$quot"}
  s=${s//"'"/"$apos"}
  printf '%s' "$s"
}

# junit_case NAME MS [STATUS MESSAGE]: appends one case; STATUS other than fail or skip means pass.
# [fn:9cf0e2] junit-case.create: records one shell test case with its time and its pass, fail or skip status
#   type: public_surface · importance: medium · effects: none · distinct_from: 74867c · verification: tests/test_junit.py · requirement: 90c0e5
junit_case() {
  local name=${1:-} ms=${2:-0} status=${3:-pass} message=${4:-}
  case $ms in
    '' | *[!0-9]*) ms=0 ;;
  esac
  case $status in
    fail | skip) ;;
    *) status=pass ;;
  esac
  _JUNIT_NAMES+=("$name")
  _JUNIT_MS+=("$ms")
  _JUNIT_STATUS+=("$status")
  _JUNIT_MSG+=("$message")
  return 0
}

# junit_write FILE SUITE: writes the recorded cases as one <testsuite>; returns 1 if FILE cannot be written.
# [fn:74867c] junit-report.persist: writes the recorded shell test cases as one JUnit XML suite with escaped names and messages
#   type: public_surface · importance: medium · effects: write · distinct_from: 9cf0e2 · verification: tests/test_junit.py · requirement: 90c0e5
junit_write() {
  local file=$1 suite=$2
  local total=${#_JUNIT_NAMES[@]} failures=0 skipped=0 time_ms=0
  local i ms status frac secs
  local s
  for ((i = 0; i < total; i++)); do
    time_ms=$((time_ms + _JUNIT_MS[i]))
    case ${_JUNIT_STATUS[i]} in
      fail) failures=$((failures + 1)) ;;
      skip) skipped=$((skipped + 1)) ;;
    esac
  done
  {
    printf '<?xml version="1.0" encoding="UTF-8"?>\n'
    printf '<testsuite name="%s" tests="%d" failures="%d" skipped="%d" time="%d.%03d">\n' \
      "$(_junit_escape "$suite")" "$total" "$failures" "$skipped" $((time_ms / 1000)) $((time_ms % 1000))
    for ((i = 0; i < total; i++)); do
      ms=${_JUNIT_MS[i]}
      frac=$((ms % 1000))
      secs=$((ms / 1000))
      printf '  <testcase classname="%s" name="%s" time="%d.%03d"' \
        "$(_junit_escape "$suite")" "$(_junit_escape "${_JUNIT_NAMES[i]}")" "$secs" "$frac"
      status=${_JUNIT_STATUS[i]}
      s=$(_junit_escape "${_JUNIT_MSG[i]}")
      case $status in
        fail)
          printf '>\n    <failure message="%s"/>\n  </testcase>\n' "$s" ;;
        skip)
          printf '>\n    <skipped message="%s"/>\n  </testcase>\n' "$s" ;;
        *)
          printf '/>\n' ;;
      esac
    done
    printf '</testsuite>\n'
  } >"$file" || return 1
  return 0
}
