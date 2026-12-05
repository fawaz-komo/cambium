.PHONY: test plate png clean

test:
	python3 -m unittest discover -s tests -t . -v

# Rebuild the plate from a local clone of requests (not vendored).
plate:
	python3 -m cambium ring ../requests -o docs/hero.svg --json examples/requests.rings.json

# Needs a Chromium/Chrome: rasterise the plate at 2x for README previews.
png:
	"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
		--headless=new --disable-gpu --no-sandbox --hide-scrollbars \
		--window-size=1600,1040 --force-device-scale-factor=2 \
		--screenshot=docs/hero.png docs/hero.svg

clean:
	rm -rf build dist *.egg-info .pytest_cache
