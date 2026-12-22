.PHONY: all svgs render photoreal site validate clean

RENDER_MODE ?= native
BADGES ?= 08-biber

all: render photoreal site validate

svgs:
	python3 scripts/generate_badge_svgs.py

render:
	xvfb-run -a python3 scripts/render_badges.py --mode $(RENDER_MODE) --badges "$(BADGES)"

photoreal:
	python3 scripts/render_photoreal.py --badges "$(BADGES)" --width 1100 --supersample 2

site:
	python3 scripts/build_site.py --output _site --badges "$(BADGES)"

validate:
	python3 scripts/validate_outputs.py --site _site --badges "$(BADGES)"

clean:
	rm -rf build _site
