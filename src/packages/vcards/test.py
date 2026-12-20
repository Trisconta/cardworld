#!/usr/bin/env python3
# -*- coding: utf-8 -*-

""" Test vcard.py mainly!
"""

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent))
import vcards
from vcards import VCardParser


def main():
    """ Just calls main script. """
    do_script(sys.argv[1:])


def do_script(args):
    param = args
    if param:
        lst = [
            VCardParser(
                Path(path).read_text(encoding="utf-8", errors='replace'),
                path=path,
                name=vcards.get_basename(path),
            )
            for path in param
        ]
    else:
        lst = [VCardParser(sample1(), name="V")]
    dump_vcard_list(lst)


def dump_vcard_list(lst, write_file=True):
    """ Dump one or more cards. """
    card, rest = lst[0], lst[1:]

    # If single card, card.name is "V", raw output
    if card.name == "V":
        # 1. Access the datetime object for REV
        print('REV Datetime:', card.rev_datetime)

        # 2. Inspect the exact sequence of fields
        for item in card.sequence:
            print(f"{item['field']} -> {repr(item['value'])}")
        # 3. Generate the HTML output
        print("\n" + "HTML >>>")
        print(card.to_html() + "<<<")
        return [(None, card.to_html() + "\n")]

    res = []
    for card in lst:
        outname = Path(card.original_path).parent / f"{card.name}.html"
        print("::: Output to:", str(outname))
        astr = card.to_html().rstrip() + "\n"
        if write_file:
            outname.write_text(astr, encoding='utf-8')
        res.append((str(outname), astr))
    return res


def sample1() -> str:
    raw_vcard_data = r"""
BEGIN:VCARD
VERSION:3.0
FN:ESCOLA secundaria Maria Amalia Vaz Carvalho
N:Carvalho;ESCOLA;secundaria Maria Amalia Vaz;;
EMAIL;TYPE=INTERNET;TYPE=HOME:213841910
NOTE:Endereço\: Rua Rodrigo da Fonseca\, 115 \n1099-069 Lisboa \n\nTelefone
 \n213841910\n213841918\n\nFax\n21 386 39 85 \n\nNovos endereços de E-mail \
 n\nDireção direcao@esmavc.org\nSecretaria Geralsecretaria@esmavc.org\nAção 
 Social Escolarase@esmavc.org\nSeção Pessoalsec_pessoal@esmavc.org\n
END:VCARD"""
    return raw_vcard_data.strip()


if __name__ == "__main__":
    main()
