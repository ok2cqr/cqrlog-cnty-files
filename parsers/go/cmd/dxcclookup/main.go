// Command dxcclookup resolves callsigns to DXCC entities from the command
// line.
//
// A transcription of parsers/pascal/tools/dxcclookup.lpr, output-compatible
// byte for byte: the sanctioned way to verify this port is to run the same
// input through both CLIs and diff the results, so every label, column
// width, quoting rule and exit code below matches the Pascal tool.
//
// Usage:
//
//	dxcclookup --call OK1AYY [--date YYYY-MM-DD] [--explain]
//	dxcclookup --csv <file>            columns: date,callsign (header ignored)
//	dxcclookup --dump-tables <dir>     write the merged tables and stop
//
//	--data <dir>       where the OK1RR files live (default: found by walking
//	                   up from the executable, then from the working directory)
//	--variant plain    use the unexpanded country.tab (default: expanded)
//
// One known deviation, shared with the Python port: when data/dxcc is found
// but incomplete, the Pascal tool dies with an unhandled EInOutError (exit
// 217); this one prints the missing-file complaint and exits 2.
package main

import (
	"bufio"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"time"

	"github.com/ok2cqr/cqrlog-cnty-files/parsers/go/dxcc"
)

var (
	stdout = bufio.NewWriterSize(os.Stdout, 1<<16)
	stderr = bufio.NewWriter(os.Stderr)
)

func out(s string) {
	stdout.WriteString(s)
	stdout.WriteByte('\n')
}

func errOut(s string) {
	stderr.WriteString(s)
	stderr.WriteByte('\n')
}

// exit is panicked with to unwind to main, which flushes and exits.
type exit int

func fail(msg string) {
	errOut("dxcclookup: " + msg)
	panic(exit(2))
}

func usage() {
	out("usage:")
	out("  dxcclookup --call SIGN [--date YYYY-MM-DD] [--explain]")
	out("  dxcclookup --csv FILE")
	out("  dxcclookup --dump-tables DIR")
	out("options:")
	out("  --data DIR        directory holding the OK1RR files")
	out("  --variant plain|expanded   which country.tab to build")
	panic(exit(0))
}

// csvQuote is RFC 4180 quoting -- country names contain commas ("Czech
// Republic, Bohemia"), so unquoted output would not be readable as CSV.
func csvQuote(s string) string {
	if strings.ContainsAny(s, ",\"") {
		return `"` + strings.ReplaceAll(s, `"`, `""`) + `"`
	}
	return s
}

// normaliseDate accepts the ISO form people actually type and converts it
// to the YYYY/MM/DD CQRLOG stores.
func normaliseDate(s string) string {
	result := strings.ReplaceAll(s, "-", "/")
	if len(result) != 10 || result[4] != '/' || result[7] != '/' {
		fail("date must be YYYY-MM-DD, got: " + s)
	}
	return result
}

const sep = string(os.PathSeparator)

func findDataDirFrom(start string) string {
	rel := filepath.Join("data", "dxcc") + sep
	dir := start + sep
	for i := 0; i < 6; i++ {
		if st, err := os.Stat(dir + rel + "Country.tab"); err == nil && st.Mode().IsRegular() {
			return dir + rel
		}
		dir = filepath.Clean(filepath.Join(dir, "..")) + sep
	}
	return ""
}

// findDataDir looks relative to the executable, so the tool works from a
// checkout without arguments, and then relative to the working directory,
// which is where `go run` leaves you.
func findDataDir() string {
	if exe, err := os.Executable(); err == nil {
		if resolved, err := filepath.EvalSymlinks(exe); err == nil {
			exe = resolved
		}
		if dir := findDataDirFrom(filepath.Dir(exe)); dir != "" {
			return dir
		}
	}
	if wd, err := os.Getwd(); err == nil {
		if dir := findDataDirFrom(wd); dir != "" {
			return dir
		}
	}
	fail("cannot find data/dxcc -- pass --data <dir>")
	return ""
}

type options struct {
	dataDir  string
	call     string
	date     string
	csv      string
	dumpDir  string
	explain  bool
	expanded bool
}

func parseArgs(argv []string) options {
	opts := options{expanded: true}
	// ParamStr past the end is the empty string.
	argAt := func(i int) string {
		if i < len(argv) {
			return argv[i]
		}
		return ""
	}
	for i := 0; i < len(argv); i++ {
		switch arg := argv[i]; arg {
		case "--call":
			i++
			opts.call = argAt(i)
		case "--date":
			i++
			opts.date = normaliseDate(argAt(i))
		case "--csv":
			i++
			opts.csv = argAt(i)
		case "--data":
			i++
			opts.dataDir = argAt(i)
		case "--dump-tables":
			i++
			opts.dumpDir = argAt(i)
		case "--explain":
			opts.explain = true
		case "--variant":
			i++
			switch argAt(i) {
			case "plain":
				opts.expanded = false
			case "expanded":
				opts.expanded = true
			default:
				fail("--variant must be plain or expanded")
			}
		case "--help", "-h":
			usage()
		default:
			fail("unknown argument: " + arg)
		}
	}

	if opts.call == "" && opts.csv == "" && opts.dumpDir == "" {
		usage()
	}
	if opts.call != "" && opts.csv != "" {
		fail("--call and --csv are mutually exclusive")
	}
	if opts.date == "" {
		opts.date = dxcc.FormatDate(time.Now())
	}
	if opts.dataDir == "" {
		opts.dataDir = findDataDir()
	} else if !strings.HasSuffix(opts.dataDir, sep) {
		opts.dataDir += sep
	}
	return opts
}

// dataError turns a missing data file into the CLI's complaint, which names
// the file by its full path.
func dataError(opts options, err error) {
	var missing *dxcc.MissingFileError
	if errors.As(err, &missing) {
		errOut("dxcclookup: dxcc.source: missing " + opts.dataDir + missing.Name)
	} else {
		errOut("dxcclookup: " + err.Error())
	}
	panic(exit(2))
}

func dumpTables(opts options) {
	target := opts.dumpDir
	if !strings.HasSuffix(target, sep) {
		target += sep
	}
	if err := os.MkdirAll(target, 0o755); err != nil {
		fail(err.Error())
	}
	fsys := os.DirFS(opts.dataDir)

	put := func(name, text string) {
		// Raw bytes: the point of this dump is that it is comparable byte
		// for byte.
		if err := os.WriteFile(target+name, []byte(text), 0o644); err != nil {
			fail(err.Error())
		}
		out(fmt.Sprintf("%-24s %10d bytes", name, len(text)))
	}

	plain, err := dxcc.BuildCountryTable(fsys, false)
	if err != nil {
		dataError(opts, err)
	}
	put("country-plain.tab", plain)
	expanded, err := dxcc.BuildCountryTable(fsys, true)
	if err != nil {
		dataError(opts, err)
	}
	put("country-expanded.tab", expanded)
	deleted, err := dxcc.BuildDeletedTable(fsys)
	if err != nil {
		dataError(opts, err)
	}
	put("country_del.tab", deleted)
}

func reportOne(engine *dxcc.Engine, callsign, date string, explain bool) {
	answer := engine.Resolve(callsign, date)
	out("callsign : " + callsign)
	out("date     : " + date)
	if !answer.Found {
		out("country  : <no match>   (lookup key " + answer.Key + ")")
		return
	}
	e := answer.Entry
	out("country  : " + e.Country)
	out("adif     : " + e.Adif)
	if answer.Deleted {
		out("status   : deleted entity")
	}
	if explain {
		table := "country.tab"
		if answer.Deleted {
			table = "country_del.tab"
		}
		out("key      : " + answer.Key)
		out("pattern  : " + answer.Pattern)
		out("continent: " + e.Continent)
		out("cq/itu   : " + e.WAZ + " / " + e.ITU)
		out("lat/lon  : " + e.Latitude + " " + e.Longitude)
		out("valid    : " + e.ValidFrom + " - " + e.ValidTo)
		out("table    : " + table)
		ambiguous := "no"
		if engine.Rules.IsAmbiguous(callsign) {
			ambiguous = "yes"
		}
		out("ambiguous: " + ambiguous)
	}
}

// reportCSV reads date,callsign rows.  Quotes are stripped; a row that does
// not have two usable columns is counted rather than quietly skipped.
func reportCSV(engine *dxcc.Engine, fileName string) {
	data, err := os.ReadFile(fileName)
	if err != nil {
		fail("no such file: " + fileName)
	}
	rows := dxcc.SplitLines(string(data))

	bad, total, noCountry := 0, 0, 0
	out("date,callsign,key,adif,country")
	for i, raw := range rows {
		line := dxcc.Trim(raw)
		if line == "" {
			continue
		}
		comma := strings.IndexByte(line, ',')
		if comma < 0 {
			bad++
			continue
		}
		date := strings.ReplaceAll(dxcc.Trim(line[:comma]), `"`, "")
		callsign := strings.ReplaceAll(dxcc.Trim(line[comma+1:]), `"`, "")
		if date == "" || callsign == "" {
			bad++
			continue
		}
		// Skip a header row rather than reporting it as unparseable.
		if i == 0 && !strings.ContainsAny(date, "-/") {
			continue
		}
		date = strings.ReplaceAll(date, "-", "/")
		answer := engine.Resolve(dxcc.UpperCase(callsign), date)
		total++
		if !answer.Found {
			noCountry++
		}
		out(date + "," + csvQuote(callsign) + "," + csvQuote(answer.Key) + "," +
			csvQuote(answer.Entry.Adif) + "," + csvQuote(answer.Entry.Country))
	}
	errOut(fmt.Sprintf("SUMMARY rows=%d nocountry=%d unparseable=%d", total, noCountry, bad))
}

func run(argv []string) {
	opts := parseArgs(argv)
	if opts.dumpDir != "" {
		dumpTables(opts)
		return
	}
	engine, err := dxcc.LoadEngine(os.DirFS(opts.dataDir), opts.expanded, nil)
	if err != nil {
		dataError(opts, err)
	}
	if opts.call != "" {
		reportOne(engine, dxcc.UpperCase(opts.call), opts.date, opts.explain)
	} else {
		reportCSV(engine, opts.csv)
	}
}

func main() {
	code := 0
	func() {
		defer func() {
			if r := recover(); r != nil {
				e, ok := r.(exit)
				if !ok {
					panic(r)
				}
				code = int(e)
			}
		}()
		run(os.Args[1:])
	}()
	stdout.Flush()
	stderr.Flush()
	os.Exit(code)
}
