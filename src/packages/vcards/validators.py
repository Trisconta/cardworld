""" vCard validators

Mainly Gemini: `https://docs.google.com/spreadsheets/d/e/2PACX-1vQl_rG_xIhPkxYzBjICx7b4qCcmSWwaSj83B1RNFF7TkzzEXOcHJyWo5g3-X9ymW-955x3dmaVsCSua/pubhtml`
"""

import re
import health


def main():
    """ Usage 1: Using default validators """
    rolodex = RolodexValidator("/tmp/rolodex")
    report = rolodex.scan()
    # Usage 2: Passing custom validator instances
    # rolodex = RolodexValidator("/tmp/rolodex", VCard3Validator(strict_crlf=True), VCard4Validator())
    valid_count = sum(1 for item in report if item["valid"])
    for item in report:
        if item["valid"]:
            print(
                "OK:", item['file'], end="\n\n",
            )
        else:
            print(
                f"[FAIL] {item['file']} ({item['validator']}): {item['errors']}",
                end="\n\n",
            )
    print(
        f"Scanned: {len(report)} | Valid: {valid_count} | Invalid: {len(report) - valid_count}"
    )


class VCard3Validator(health.Healthy):
    """Base validator for vCard 3.0 (RFC 2426)."""
    EXPECTED_VERSION = "3.0"
    REQUIRED_PROPERTIES = {"BEGIN", "VERSION", "FN", "N", "END"}

    def __init__(self, strict_crlf: bool = False, name: str = "V3"):
        """ strict_crlf=True enforces \r\n line endings per RFC standard """
        super().__init__(name)
        self.strict_crlf = strict_crlf
        self.errors, self.warns = [], []

    def _unfold_lines(self, raw_text: str) -> list[str]:
        """Unfolds multi-line values (lines starting with space or tab)."""
        if self.strict_crlf and "\r\n" not in raw_text:
            self.errors.append(
                "Standard requires CRLF (\\r\\n) line endings."
            )

        # Normalize line endings and unfold continuations
        normalized = raw_text.replace("\r\n", "\n")
        unfolded = re.sub(r"\n[ \t]", "", normalized)
        return [line for line in unfolded.split("\n") if line.strip()]

    def _parse_line(self, line: str) -> tuple[str, list[str], str] | None:
        """Splits a line into (PROPERTY, [PARAMETERS], VALUE)."""
        if ":" not in line:
            self.errors.append(
                f"Invalid line (missing ':' delimiter): '{line}'"
            )
            return None

        left, value = line.split(":", 1)
        parts = left.split(";")
        prop_name = parts[0].upper()
        params = [p.upper() for p in parts[1:]]

        # Strip grouping prefix if present (e.g., item1.TEL -> TEL)
        if "." in prop_name:
            prop_name = prop_name.split(".", 1)[1]

        return prop_name, params, value

    def _validate_version_specifics(
        self, parsed_lines: list[tuple[str, list[str], str]]
    ):
        """Validation rules specific to vCard 3.0."""
        for prop, params, value in parsed_lines:
            if prop == "VERSION" and value.strip() != self.EXPECTED_VERSION:
                self.warns.append(
                    f"Invalid version: expected '{self.EXPECTED_VERSION}',"
                    f" got '{value}'."
                )
            # In v3.0, 'N' must have 5 semicolon-separated components
            if prop == "N":
                components = re.split(r"(?<!\\);", value)
                if len(components) != 5:
                    self.errors.append(
                        f"Property 'N' must have 5 semicolon-separated"
                        f" components, found {len(components)}."
                    )

    def validate(self, vcard_text: str) -> tuple[bool, list[str]]:
        """Runs validation and returns (is_valid, error_list)."""
        self.errors = []
        lines = self._unfold_lines(vcard_text)

        if not lines:
            return False, ["vCard content is empty."]

        parsed_lines = []
        for line in lines:
            parsed = self._parse_line(line)
            if parsed:
                parsed_lines.append(parsed)

        if not parsed_lines:
            return False, self.errors

        # Validate start and end markers
        if parsed_lines[0][0] != "BEGIN" or parsed_lines[0][2].upper() != "VCARD":
            self.errors.append("vCard must start with 'BEGIN:VCARD'.")

        if parsed_lines[-1][0] != "END" or parsed_lines[-1][2].upper() != "VCARD":
            self.errors.append("vCard must end with 'END:VCARD'.")

        # Validate required properties
        present_props = {prop for prop, _, _ in parsed_lines}
        missing = self.REQUIRED_PROPERTIES - present_props
        if missing:
            self.errors.append(
                f"Missing required properties: {', '.join(sorted(missing))}"
            )

        # Run version-specific checks
        self._validate_version_specifics(parsed_lines)

        return len(self.errors) == 0, self.errors


class VCard4Validator(VCard3Validator):
    """Validator subclass for vCard 4.0 (RFC 6350)."""
    EXPECTED_VERSION = "4.0"
    # In v4.0, 'N' is no longer mandatory
    REQUIRED_PROPERTIES = {"BEGIN", "VERSION", "FN", "END"}

    def _validate_version_specifics(
        self, parsed_lines: list[tuple[str, list[str], str]]
    ):
        """ Reuse base checks (version match and N component count if present) """
        super()._validate_version_specifics(parsed_lines)

        # RFC 6350 rule: VERSION must appear immediately after BEGIN:VCARD
        if len(parsed_lines) > 1 and parsed_lines[1][0] != "VERSION":
            self.errors.append(
                "In vCard 4.0, 'VERSION:4.0' must appear immediately after"
                " 'BEGIN:VCARD'."
            )

        for prop, params, value in parsed_lines:
            # RFC 6350 rule: TYPE=PREF was replaced by PREF=1..100
            for param in params:
                if param == "TYPE=PREF" or (
                    param.startswith("TYPE=") and "PREF" in param
                ):
                    self.errors.append(
                        f"Property '{prop}': 'TYPE=PREF' is invalid in v4.0"
                        " (use 'PREF=1')."
                    )

import re
from pathlib import Path
from typing import Protocol


class VCardValidatorProtocol(Protocol):
    """Generic interface expected from any vCard validator."""

    def validate(self, vcard_text: str) -> tuple[bool, list[str]]:
        ...


class RolodexValidator:
    """Scans a directory of vCards and runs the proper validator per file."""

    def __init__(
        self,
        path: str | Path,
        v3_validator: VCardValidatorProtocol | None = None,
        v4_validator: VCardValidatorProtocol | None = None,
    ):
        self.path = Path(path)
        self.v3_validator = v3_validator or VCard3Validator()
        self.v4_validator = v4_validator or VCard4Validator()

    def _detect_version(self, vcard_text: str) -> float:
        """Extracts numeric VERSION from vCard text. Defaults to 3.0 if missing."""
        match = re.search(
            r"^VERSION\s*:\s*([0-9]+(?:\.[0-9]+)?)",
            vcard_text,
            re.MULTILINE | re.IGNORECASE,
        )
        if match:
            return float(match.group(1))
        return 3.0

    def select_validator(self, vcard_text: str) -> VCardValidatorProtocol:
        """Returns v3 validator if version <= 3.0, otherwise v4 validator."""
        if self._detect_version(vcard_text) <= 3.0:
            return self.v3_validator
        return self.v4_validator

    def validate_file(self, filepath: str | Path) -> dict:
        """Validates a single .vcf file and returns a structured result."""
        file_path = Path(filepath)
        try:
            content = file_path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            return {
                "file": file_path.name,
                "validator": None,
                "valid": False,
                "errors": [f"Could not read file: {exc}"],
            }

        validator = self.select_validator(content)
        is_valid, errors = validator.validate(content)

        return {
            "file": file_path.name,
            "validator": validator.__class__.__name__,
            "valid": is_valid,
            "errors": errors,
        }

    def scan(self, pattern: str = "*.vcf") -> list[dict]:
        """Scans all matching vCard files in the configured path."""
        results = []
        for vcf_file in sorted(self.path.glob(pattern)):
            if vcf_file.is_file():
                results.append(self.validate_file(vcf_file))
        return results


if __name__ == "__main__":
    main()
