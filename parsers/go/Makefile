# Convenience targets mirroring parsers/pascal/Makefile.  Needs the Go
# toolchain only -- no modules to download, no data preparation: the tables
# are assembled from ../../data/dxcc when the suite starts.
#
#   make            build bin/dxcclookup
#   make test       run the suite
#   make race       the suite under the race detector (the concurrency claim)
#   make compare    differential verification against the Pascal reference
#   make clean

GO ?= go

.PHONY: all lookup test race compare clean

all: lookup

lookup:
	$(GO) build -o bin/dxcclookup ./cmd/dxcclookup

test:
	$(GO) vet ./...
	$(GO) test ./...

race:
	$(GO) test -race -count=1 ./...

compare:
	GO=$(GO) tools/compare-with-pascal.sh

clean:
	rm -rf bin
	$(GO) clean -testcache
