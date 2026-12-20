#!/usr/bin/env python3
# -*- coding: utf-8 -*-

""" Classes to handle vcard(s)
"""

import health
from datetime import datetime, timezone
import html

# pylint: disable=missing-function-docstring


class Handler(health.Healthy):
    """ Generic handlers/ converters. """
    def __init__(self, path, name: str):
        super().__init__(name)
        self.original_path = path

    def _parse_rev(self, rev_str: str) -> datetime | None:
        """Converts the REV field into a timezone-aware Python datetime when possible."""
        clean_rev = rev_str.strip()
        try:
            # Python 3.11+ suports ISO 8601 directly, including the tail 'Z' character
            dttm = datetime.fromisoformat(clean_rev)
            if dttm.tzinfo is not None:
                # Converte de UTC para o fuso horário local da máquina (ex: Europe/Lisbon)
                return dttm.astimezone()
            return dttm
        except ValueError:
            pass
        # Fallback to old REV formats, without separators (e.g.: 20261211T192916Z)
        for fmt in ('%Y%m%dT%H%M%SZ', '%Y%m%dT%H%M%S', '%Y-%m-%d'):
            try:
                dttm = datetime.strptime(clean_rev, fmt)
                if clean_rev.endswith('Z'):
                    return dttm.replace(tzinfo=timezone.utc).astimezone()
                return dttm
            except ValueError:
                continue
        return None

    def _old_parse_rev(self, rev_str: str) -> datetime | None:
        """Converts the REV field into a Python datetime instance."""
        clean_rev = rev_str.strip()
        formats = ['%Y-%m-%dT%H:%M:%SZ', '%Y%m%dT%H%M%SZ', '%Y-%m-%d']
        for fmt in formats:
            try:
                return datetime.strptime(clean_rev, fmt)
            except ValueError:
                continue
        return None


class VCardParser(Handler):
    """ Typical VCard(s) """
    # Technical fields ignored during HTML export
    IGNORED_FIELDS = {'BEGIN', 'END', 'VERSION', 'PRODID'}

    # Friendly English labels for common vCard fields
    LABELS = {
        'FN': 'Name',
        'N': 'Structured Name',
        'TEL': 'Phone',
        'EMAIL': 'Email',
        'ADR': 'Address',
        'ORG': 'Organization',
        'TITLE': 'Title',
        'NOTE': 'Notes',
        'URL': 'Website',
        'BDAY': 'Birthday',
        'REV': 'Last Updated',
    }

    def __init__(self, raw_vcard: str, path: str="", name: str="V"):
        super().__init__(path, name)
        self.raw_vcard = raw_vcard
        self.fields_dict = {}  # Grouped by field name
        self.sequence = []  # Exact sequence as they appear in the card
        self.rev_datetime = None  # datetime object for the REV field
        self._parse()

    def _fix_encoding(self, text: str) -> str:
        """Fixes common UTF-8 read as Latin-1 mojibake issues (e.g., Endere..o -> Enderec,o)."""
        try:
            return text.encode('latin1').decode('utf-8')
        except (UnicodeEncodeError, UnicodeDecodeError):
            return text

    def _unescape(self, text: str) -> str:
        """Cleans standard vCard escape sequences."""
        text = self._fix_encoding(text)
        text = text.replace('\\n', '\n').replace('\\N', '\n')
        text = text.replace('\\,', ',').replace('\\;', ';').replace('\\:', ':')
        return text.strip()

    def _unfold_lines(self, raw_text: str) -> list[str]:
        """Unfolds lines broken by character limits (RFC 6350)."""
        unfolded = []
        for line in raw_text.splitlines():
            if line.startswith((' ', '\t')) and unfolded:
                unfolded[-1] += line[1:]
            elif line.strip():
                unfolded.append(line)
        return unfolded

    def _parse(self):
        lines = self._unfold_lines(self.raw_vcard)
        for line in lines:
            if ':' not in line:
                continue
            key_part, value_part = line.split(':', 1)
            parts = key_part.split(';')
            field_name = parts[0].upper().strip()
            if field_name in self.IGNORED_FIELDS:
                continue

            params = parts[1:]  # e.g., ['TYPE=WORK', 'TYPE=pref']
            # Special handling for REV
            if field_name == 'REV':
                self.rev_datetime = self._parse_rev(value_part)
                clean_value = self.rev_datetime or value_part.strip()
            else:
                clean_value = self._unescape(value_part)

            entry = {
                'field': field_name,
                'params': params,
                'value': clean_value,
            }

            # 1. Record in exact sequence
            self.sequence.append(entry)

            # 2. Record in dictionary (using lists to support multiple TEL/EMAIL fields)
            if field_name not in self.fields_dict:
                self.fields_dict[field_name] = []
            self.fields_dict[field_name].append(entry)

    def _format_params(self, params: list[str]) -> str:
        """Extracts readable labels from parameters (e.g., TYPE=WORK -> (Work))."""
        types = []
        for p in params:
            if p.upper().startswith('TYPE='):
                val = p.split('=', 1)[1]
                if val.lower() != 'pref':  # Ignore 'pref' to keep output clean
                    types.append(val.capitalize())
        return f" ({', '.join(types)})" if types else ''

    def to_html(self) -> str:
        """ Generates a clean HTML representation containing only relevant data. """
        html_parts = [
            '<div class="vcard-card" style="font-family: sans-serif; border:'
            ' 1px solid #ddd; padding: 16px; border-radius: 8px; max-width:'
            ' 500px;">'
        ]

        for item in self.sequence:
            field = item['field']
            # Ignore technical fields and skip 'N' if 'FN' exists to avoid duplicating the name
            if field in self.IGNORED_FIELDS:
                continue
            if field == 'N' and 'FN' in self.fields_dict:
                continue

            label = self.LABELS.get(field, field)
            param_str = self._format_params(item['params'])
            val = item['value']

            if field == 'FN':
                html_parts.append(
                    f'<h2 style="margin-top: 0;">{html.escape(str(val))}</h2>'
                )
            elif field == 'REV':
                date_str = (
                    val.strftime('%Y-%m-%d at %H:%M')
                    if isinstance(val, datetime) else str(val)
                )
                html_parts.append(
                    '<p style="font-size: 0.85em; color: #666; margin-bottom:'
                    f' 0; border-top: 1px solid #eee; padding-top: 8px;">'
                    f'<strong>{label}:</strong> {html.escape(date_str)}</p>'
                )
            elif field == 'NOTE':
                # Convert newlines to <br> to preserve note formatting
                formatted_note = html.escape(str(val)).replace('\n', '<br>')
                html_parts.append(
                    f'<div style="margin: 12px 0; background: #f9f9f9; padding:'
                    f' 10px; border-radius: 4px;">'
                    f'<strong>{label}:</strong><br>{formatted_note}</div>'
                )
            elif field == 'EMAIL':
                safe_val = html.escape(str(val))
                html_parts.append(
                    f'<p><strong>{label}{param_str}:</strong> <a'
                    f' href="mailto:{safe_val}">{safe_val}</a></p>'
                )
            elif field == 'TEL':
                safe_val = html.escape(str(val))
                html_parts.append(
                    f'<p><strong>{label}{param_str}:</strong> <a'
                    f' href="tel:{safe_val}">{safe_val}</a></p>'
                )
            else:
                # Generic fallback for other fields (ADR, ORG, URL, etc.)
                clean_str = str(val).replace(';', ' ').strip()
                html_parts.append(
                    f'<p><strong>{label}{param_str}:</strong>'
                    f' {html.escape(clean_str)}</p>'
                )

        html_parts.append('</div>')
        return '\n'.join(html_parts)
