SHELL := /bin/bash
PY := /usr/bin/python3 -I

# Files are found, not listed, so new scripts are covered automatically.
BASH_FILES = $(sort $(shell find shell tests -type f \( -name '*.sh' -o -name '*.bash' \) 2>/dev/null) \
             $(shell grep -lsE '^#!.*[/ ]bash( |$$)' $$(find bin -type f 2>/dev/null) /dev/null))
FISH_FILES = $(sort $(shell find shell tests -type f -name '*.fish' 2>/dev/null))
PY_FILES = $(sort $(shell find lib tests -type f -name '*.py' 2>/dev/null) \
           $(shell grep -lsE '^#!.*python3' $$(find bin cmd -type f 2>/dev/null) /dev/null))

.PHONY: check check-basic check-formulae check-locale test fmt po locale

# Translations: English source strings in the code, German catalog in po/de.po, compiled to
# locale/de/LC_MESSAGES/p94brew.mo (committed: the tap runs straight from its clone).
POT = po/p94brew.pot
MO = locale/de/LC_MESSAGES/p94brew.mo
SHELL_I18N = $(shell grep -lsE '^#!.*[/ ]bash( |$$)' $$(find bin -type f 2>/dev/null) /dev/null)

check-basic:
	@for f in $(BASH_FILES); do bash -n "$$f" || exit 1; done
	@for f in $(FISH_FILES); do fish --no-execute "$$f" || exit 1; done
	@$(PY) -m py_compile $(PY_FILES)
	@$(PY) -m unittest discover -s tests/unit -t .
	@$(MAKE) --no-print-directory check-locale
	@echo "check-basic: ok"

check: check-basic
	@command -v shellcheck >/dev/null || { echo "check: Fehler: shellcheck fehlt; installieren: brew install shellcheck" >&2; exit 1; }
	@command -v ruff >/dev/null || { echo "check: Fehler: ruff fehlt; installieren: brew install ruff" >&2; exit 1; }
	@if [ -n "$(BASH_FILES)" ]; then shellcheck -x $(BASH_FILES); fi
	@ruff check lib tests
	@ruff format --check lib tests
	@echo "check: ok"

# Formulae are checked from the tap clone, so commit and fast-forward the tap first.
check-formulae:
	@for f in Formula/*.rb; do [ -e "$$f" ] || continue; n=$$(basename "$$f" .rb); \
	  brew style --formula "weegee/p94/$$n" && brew audit --formula "weegee/p94/$$n" || exit 1; done
	@echo "check-formulae: ok"

test:
	@$(PY) -m unittest discover -s tests/unit -t . -v

fmt:
	@ruff format lib tests

# Extract the texts and merge them into po/de.po. Translate new entries, then run `make locale`.
po:
	@xgettext --from-code=UTF-8 --language=Python -k_ -kN_ -kngettext:1,2 --add-comments=TRANSLATORS \
	  --package-name=homebrew-p94 -o $(POT) $$(find lib -name '*.py' | sort)
	@xgettext --from-code=UTF-8 --language=Shell -k_ -kngettext:1,2 --add-comments=TRANSLATORS \
	  --join-existing -o $(POT) $(SHELL_I18N)
	@msgmerge -q --update --no-fuzzy-matching --backup=none po/de.po $(POT)

locale: $(MO)

$(MO): po/de.po
	@mkdir -p $(dir $(MO))
	@msgfmt --check -o $(MO) po/de.po

# The catalog compiles, has no open or fuzzy entry, and the committed .mo is current.
check-locale:
	@msgfmt --check -o - po/de.po | cmp -s - $(MO) || { echo "check-locale: error: $(MO) is not current; run: make locale" >&2; exit 1; }
	@test -z "$$(msgattrib --untranslated --fuzzy po/de.po)" || { echo "check-locale: error: po/de.po has untranslated or fuzzy entries; run: make po" >&2; exit 1; }
