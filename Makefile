.PHONY: all svgs render site validate clean

RENDER_MODE ?= auto

all: render site validate

svgs:
	python3 scripts/generate_badge_svgs.py

render:
	python3 scripts/render_badges.py --mode $(RENDER_MODE)

site:
	python3 scripts/build_site.py --output _site

validate:
	python3 scripts/validate_outputs.py --site _site

clean:
	rm -rf build _site
