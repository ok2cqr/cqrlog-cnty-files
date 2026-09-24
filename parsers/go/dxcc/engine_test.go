package dxcc

// Additions specific to the Go port: the Engine convenience layer, and the
// concurrency claim a web service relies on.  Run with -race (make race) for
// the second to mean anything.

import (
	"os"
	"sync"
	"testing"
	"testing/fstest"
	"time"
)

var memoEngine memo

func testEngine(t *testing.T) *Engine {
	dir := dxccDataDir(t)
	v := memoEngine.get(func() interface{} {
		e, err := LoadEngine(os.DirFS(dir), true, nil)
		if err != nil {
			return err
		}
		return e
	})
	if err, ok := v.(error); ok {
		t.Fatal(err)
	}
	return v.(*Engine)
}

func TestEngineResolvesDeletedFirst(t *testing.T) {
	e := testEngine(t)
	a := e.Resolve("OK1AYY", "1992/12/12")
	if !a.Found || !a.Deleted || a.Entry.Country != "Czechoslovakia" || a.Entry.Adif != "218" || a.Pattern != "OK" {
		t.Errorf("OK1AYY in 1992: got %+v / %+v", a, *a.Entry)
	}
	a = e.Resolve("OK1AYY", "2020/01/01")
	if !a.Found || a.Deleted || a.Entry.Adif != "503" {
		t.Errorf("OK1AYY in 2020: got %+v / %+v", a, *a.Entry)
	}
}

func TestEngineNoCountryHasEmptyEntry(t *testing.T) {
	a := testEngine(t).Resolve("OK1ABC/MM", "2020/01/01")
	if a.Found || a.Key != "?" || a.Entry == nil || a.Entry.Country != "" {
		t.Errorf("maritime mobile: got %+v", a)
	}
}

func TestEngineAgreesWithTheTwoStageComposition(t *testing.T) {
	e := testEngine(t)
	for _, call := range []string{"OK1AYY", "LU1AAA/Z", "KL7AA/1", "DL1ABC/F", "OK1A/BA0AX", "VP2E/G4XYZ"} {
		for _, date := range []string{"1970/06/15", "1992/12/12", "2020/01/01"} {
			key := e.Resolver.EffectiveCallsign(call, date).Key
			table := e.Deleted
			index := table.Find(key, date, MatchPrefix)
			if index == -1 {
				table = e.Valid
				index = table.Find(key, date, MatchPrefix)
			}
			a := e.Resolve(call, date)
			if a.Key != key || a.Found != (index != -1) || (index != -1 && a.Entry != table.Entry(index)) {
				t.Errorf("%s on %s: Resolve disagrees with the composition", call, date)
			}
		}
	}
}

func TestLoadEngineReportsMissingFile(t *testing.T) {
	_, err := LoadEngine(fstest.MapFS{"Country.tab": {Data: []byte("OK|x|EU|||||||R|\n")}}, true, nil)
	missing, ok := err.(*MissingFileError)
	if !ok || missing.Name != "CallResolution.tbl" {
		t.Errorf("expected a MissingFileError for CallResolution.tbl, got %v", err)
	}
}

func TestFormatDate(t *testing.T) {
	if got := FormatDate(time.Date(1992, 12, 2, 23, 0, 0, 0, time.UTC)); got != "1992/12/02" {
		t.Errorf("FormatDate = %s", got)
	}
}

func TestConcurrentResolveIsSafe(t *testing.T) {
	// The web-service shape: one Engine, many goroutines.  Every goroutine
	// must get the same answers a sequential run gets.
	e := testEngine(t)
	calls := []string{"OK1AYY", "LU1AAA/Z", "KL7AA/1", "DL1ABC/F", "OK1A/BA0AX", "W1AW", "JA1ABC", "ok1abc"}
	want := make([]Answer, len(calls))
	for i, c := range calls {
		want[i] = e.Resolve(c, "1992/12/12")
	}
	var wg sync.WaitGroup
	for g := 0; g < 8; g++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for n := 0; n < 200; n++ {
				for i, c := range calls {
					got := e.Resolve(c, "1992/12/12")
					if got.Key != want[i].Key || got.Found != want[i].Found || got.Deleted != want[i].Deleted ||
						got.Pattern != want[i].Pattern || *got.Entry != *want[i].Entry {
						t.Errorf("%s: concurrent answer differs", c)
						return
					}
				}
			}
		}()
	}
	wg.Wait()
}

func BenchmarkLoadEngine(b *testing.B) {
	fsys := os.DirFS(dxccDataDir(b))
	for i := 0; i < b.N; i++ {
		if _, err := LoadEngine(fsys, true, nil); err != nil {
			b.Fatal(err)
		}
	}
}

func BenchmarkResolve(b *testing.B) {
	dir := dxccDataDir(b)
	e, err := LoadEngine(os.DirFS(dir), true, nil)
	if err != nil {
		b.Fatal(err)
	}
	calls := []string{"OK1AYY", "LU1AAA/Z", "KL7AA/1", "DL1ABC/F", "OK1A/BA0AX", "W1AW", "JA1ABC", "VP2E/G4XYZ"}
	b.ResetTimer()
	for i := 0; i < b.N; i++ {
		e.Resolve(calls[i%len(calls)], "2020/01/01")
	}
}
