(*
 ***************************************************************************
 *                                                                         *
 *   This program is free software; you can redistribute it and/or modify  *
 *   it under the terms of the GNU General Public License as published by  *
 *   the Free Software Foundation; either version 2 of the License.        *
 *                                                                         *
 ***************************************************************************
*)

{ Phase 0: proves the shipped data is present, that uDxccSource assembles it
  and that the engine loads the result.  If this fails, nothing else in the
  suite is meaningful. }

unit tSmoke;

{$mode objfpc}{$H+}

interface

uses
  Classes, SysUtils, fpcunit, testregistry;

type
  TSmokeTest = class(TTestCase)
  published
    procedure DxccDataIsPresent;
    procedure MiniTableLoads;
    procedure PlainTableLoads;
    procedure ExpandedTableIsLarger;
    procedure DeletedTableLoads;
    procedure MissingFileDoesNotCrash;
    procedure MergeOrderIsCountryCallResolutionArea;
  end;

implementation

uses
  uDxccTableIntf, uModernTable, uTestData, uDxccSource;

procedure TSmokeTest.DxccDataIsPresent;
begin
  AssertTrue('data/dxcc is incomplete -- expected the OK1RR files in ' +
    DxccDataDir, HaveDxccData);
end;

procedure TSmokeTest.MiniTableLoads;
var
  T: IDxccTable;
begin
  T := TModernTable.Create(MiniTable);
  { 30 lines, but several carry more than one mark. }
  AssertTrue('mini.tab should yield more than 30 marks, got ' + IntToStr(T.Count),
    T.Count > 30);
end;

procedure TSmokeTest.PlainTableLoads;
var
  T: IDxccTable;
begin
  T := TModernTable.Create(PlainTable);
  { Pinned so that a data refresh which silently loses half the file is caught
    here, rather than as a puzzling resolution change somewhere else.

    21560 -> 21564 when the two OK1/OK2 lines from
    docs/proposals/ctyfiles-ok-license-gap-1993-2005.md were applied to
    AreaOK1RR.tbl: two lines carrying two marks each.

    21564 -> 21566 when the India VU2[1-9]%% / VU3[1-9]%% lines from
    docs/proposals/ctyfiles-india-vu22-vu33-2025.md were applied: two new
    lines of one mark each (VU2 VU3 was split in two, marks unchanged).

    21566 -> 23707 when the 2141 exact-call CQ/ITU zone corrections from
    docs/proposals/ctyfiles-zones-ad1c-2026.md were appended to
    CallResolution.tbl, one mark each.

    23707 -> 23925 with docs/proposals/ctyfiles-ad1c-review-2026.md: 11
    prefix marks in AreaOK1RR.tbl, 6 held-back zone calls and 201 entity
    corrections in CallResolution.tbl.

    23925 -> 24008 with the second AD1C pass (same proposal): 14 UK
    Intermediate/Foundation prefix marks in AreaOK1RR.tbl, 9 FCC-checked US
    calls and 60 dated special/DXpedition/UK calls in CallResolution.tbl.

    24008 -> 24012 with docs/proposals/ctyfiles-prefix-schemes-2026.md: DN9
    class N, 9W3 class C, 5Z1/5Z2 in AreaOK1RR.tbl.

    24012 -> 24053 with docs/proposals/ctyfiles-ad1c-cty3640.md: 25 zone,
    4 US-entity and 12 dated calls in CallResolution.tbl from AD1C CTY-3640.

    24053 -> 24100 with docs/proposals/ctyfiles-ad1c-cty3641.md: 47 dated
    W1AW/<area><state> calls in CallResolution.tbl.
    Any other movement wants explaining before this number is edited. }
  AssertEquals('mark count of the plain country.tab', 24100, T.Count);
end;

procedure TSmokeTest.ExpandedTableIsLarger;
var
  Plain, Expanded: IDxccTable;
begin
  Plain    := TModernTable.Create(PlainTable);
  Expanded := TModernTable.Create(ExpandedTable);
  AssertTrue('the %-expanded table must hold more marks',
    Expanded.Count > Plain.Count);
end;

procedure TSmokeTest.DeletedTableLoads;
var
  T: IDxccTable;
begin
  T := TModernTable.Create(DeletedTable);
  AssertTrue('country_del.tab should hold marks, got ' + IntToStr(T.Count),
    T.Count > 0);
end;

procedure TSmokeTest.MissingFileDoesNotCrash;
var
  T: IDxccTable;
begin
  { LoadFromFile reports the problem and marks the table unloaded; it does
    not raise. }
  T := TModernTable.CreateFromFile(DataDir + 'no-such-file.tab');
  AssertEquals('a table that failed to load reports no marks', 0, T.Count);
end;

{ The concatenation order is load-bearing: the sort is stable and Find keeps
  the first of two equally good candidates, so whichever file contributed a
  mark first wins a tie.  Assert the order rather than trusting the constant. }
procedure TSmokeTest.MergeOrderIsCountryCallResolutionArea;
begin
  AssertEquals(3, Length(CountryFileNames));
  AssertEquals('Country.tab',        CountryFileNames[0]);
  AssertEquals('CallResolution.tbl', CountryFileNames[1]);
  AssertEquals('AreaOK1RR.tbl',      CountryFileNames[2]);
end;

initialization
  RegisterTest(TSmokeTest);

end.
