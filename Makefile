.PHONY: all svgs render photoreal photoreal-gif density overlap site validate clean

RENDER_MODE ?= native
BADGES ?=

all: render photoreal photoreal-gif density overlap site validate

svgs:
	python3 scripts/generate_biber_svg.py
	python3 scripts/generate_refined_badges.py

render:
	xvfb-run -a python3 scripts/render_badges.py --mode $(RENDER_MODE) --badges "$(BADGES)"

photoreal:
	python3 scripts/render_photoreal.py --badges "$(BADGES)" --width 1100 --supersample 2

photoreal-gif:
	python3 scripts/render_light_gif.py --badges "$(BADGES)" --width 600 --supersample 2 --frames 36 --duration-ms 110 --colors 128

density:
	python3 scripts/render_density_heatmap.py --badges "$(BADGES)" --width 1100

overlap:
	python3 scripts/render_layer_overlap.py --badges "$(BADGES)" --width 1100

site:
	python3 scripts/build_site.py --output _site --badges "$(BADGES)"

validate:
	python3 scripts/validate_outputs.py --site _site --badges "$(BADGES)"

clean:
	rm -rf build _site
