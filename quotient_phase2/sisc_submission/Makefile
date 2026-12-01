LATEXMK ?= latexmk
MAIN ?= main_sisc

.PHONY: all pdf clean distclean check-log

all: pdf check-log

pdf:
	$(LATEXMK) -pdf -bibtex -interaction=nonstopmode -halt-on-error $(MAIN).tex

check-log:
	@if grep -E "LaTeX Warning: (Citation|Reference)|Undefined control sequence|! LaTeX Error" $(MAIN).log; then \
		echo "ERROR: Unresolved citations/references or LaTeX errors found in $(MAIN).log"; \
		exit 1; \
	else \
		echo "PASS: Zero undefined citations/references or LaTeX errors in $(MAIN).log"; \
	fi

clean:
	$(LATEXMK) -c $(MAIN).tex
	rm -f $(MAIN).bbl $(MAIN).blg $(MAIN).run.xml

distclean: clean
	rm -f $(MAIN).pdf
