# General: low

## DeadCode: Code that nothing uses is removed

Look for what the change leaves behind: a parameter every caller passes the same value for, a branch whose condition can no longer be true, a finished feature flag, an old version kept beside the new one, code in comments. Check for use by reflection, configuration or other repositories first.

**Fix**: delete it. The history keeps it.

## DeepNesting: The main path is not buried in conditions

When the real work sits three or more levels deep, a reader must hold every condition above it to know when it runs.

**Fix**: return early for each case that ends the work, and extract the body of an inner loop that has a clear name.

## CommentWithoutWhy: Comments explain what the code cannot

Code that looks wrong or needless, such as a workaround, a fixed order or an odd limit, gets "corrected" by the next reader when nothing says why it is there. A comment that repeats the code, or no longer matches it, costs attention and misleads.

**Fix**: write the reason beside the surprising line, and delete or correct the rest.

## ReinventedHelper: Existing code is used before new code is written

A hand-written version of what the standard library, a dependency already in use or this repository offers must be maintained, and usually misses cases the original handles. Search the repository before accepting a new helper.

**Fix**: call the existing one, or extend it when it nearly fits.

## InconsistentTerm: One concept has one name

A second word for a known thing, or one word for two things, makes readers look for a difference that is not there, or miss one that is. The project's glossary and the words its users say come first, then the names around the change.

**Fix**: use the established word in types, functions, fields and messages alike.
