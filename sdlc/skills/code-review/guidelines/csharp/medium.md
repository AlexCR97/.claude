# C#: medium

## RepeatedEnumeration: A lazy sequence is not enumerated twice

An `IEnumerable<T>` may be a query: each `Any`, `Count` or `foreach` runs it again, with the cost repeated and perhaps a different result. An `IQueryable<T>` passed on as `IEnumerable<T>` also does its later filters in memory, after loading every row.

**Fix**: call `ToList` once where the sequence is used more than once, and accept `IReadOnlyCollection<T>` where the method needs that. Finish filtering before leaving `IQueryable<T>`.

## SilentDefault: "Not found" is never the default of a value type

`FirstOrDefault`, `default` or an unchecked `TryGetValue` gives `0`, `false`, an empty `Guid` or a tuple of nulls, which look like real results.

**Fix**: return `T?` and `null`, projecting to a nullable first (`Select(x => (int?)x)`), or use `First` where the item must exist.

## EnumZeroValue: The zero value of an enum means "not set"

A field that nothing assigned, or a value missing from JSON, holds `0`. When the first member is a real state, such as `Active`, missing data passes as that state.

**Fix**: name the zero `Unknown` or `None`, and reject it where a real value is required. In an enum that is already stored, add no zero that shifts the other numbers.

## BlankString: Required text is checked with `IsNullOrWhiteSpace`

`IsNullOrEmpty` accepts `"   "`, so a blank name or key passes validation and is stored.

**Fix**: use `string.IsNullOrWhiteSpace`, unless spaces are a valid value there.

## FrozenOptions: A setting meant to change at runtime is not read once

`IOptions<T>`, or a value copied from `IConfiguration` in the constructor of a singleton, keeps its startup value until the process restarts. Report it only for a setting expected to change while running, such as a feature switch.

**Fix**: inject `IOptionsMonitor<T>` and read `CurrentValue` at the time of use, or use `IOptionsSnapshot<T>` in a scoped service.

## RecordCollectionEquality: A record holding a collection is not compared by value

A record compares a `List<T>` or array member by reference, so two records with equal contents are unequal, and fail as dictionary keys or in `Distinct`. A `with` copy also shares the same list with the original.

**Fix**: where equality matters, implement `Equals` and `GetHashCode` over the contents, or use a collection type that compares by value. Copy the list in `with` where either side can change it.
