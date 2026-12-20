# Python General Functions, Shortcuts, and Help Operations
This document contains the general functions that I have created or use in Python, the general shortcuts that I use to navigate the Spyder environment, and a help operations comparison between R and Python. 

## Quick Access
* **Core Code:** [View Python Utility Functions (`.py`)](./updated_travis_functions.py)

## Current Spyder Shortcuts
### Panel Navigation
*Ctrl + Shift + 1* = Focus to Editor  
*Ctrl + Shift + 2* = Focus to Console 
*Ctrl + Shift + 3* = Focus to Help  
*Ctrl + Shift + 4* = Focus to Plot  
*Ctrl + Shift + 5* = Focus to Variables/Environment  
*Ctrl + Shift + 6* = Focus to History


### Other
*Ctrl + Shift + Z* = Comment/Uncomment Section  
*Ctrl + Return* = Run Code  
*Alt + Return* = Run Current Line and Advance  
*Ctrl + Alt + Return* = Run Code from Start to Current Selection  
*Alt + Shift + Return* = Run Code Starting from Current Selection  
*Ctrl + R* = Find and Replace Text  
*Ctrl + Shift + E* = Generate Docstring (only usable within a function definition)  
*Ctrl + Alt + I* = Activate Code Formatter

### Not Keyboard Shortcuts
* In Spyder, insert a section by typing "# %%" followed by the title; this functions similarly to "Insert a section" in RStudio  
* In Spyder, to query a method of a data type, use the format "datatype.method?"; for example, to query the method ".sort_values()" of the pandas.DataFrame type, we input "pandas.DataFrame.sort_values?" into the console
    > <sub>**IMPORTANT NOTE**: If the pandas library is imported under a different name, such as `import pandas as pd` -> `pd`, then replace the initial `pandas` with `pd`: `pd.DataFrame.sort_values?`</sub>
* In Spyder, when working with the `pathlib` library, the initial "Run file" {*Ctrl + Return*} sets the current working directory to that script's path/folder

## Help Operations R/Python Comparison

| Intention | Python Framework | R Framework |
| :--- | :--- | :--- |
| **Inspect Object Data Structure** | `type(obj)` or `obj.dtypes` | `str(obj)` or `attributes()` |
| **Read Specific Function Docs** | `help(func)` | `?func` or `help(func)` |
| **Search Globally by Concept Keyword** | ~~none~~ | `??"keyword"` or `help.search()` |
| **List Available Package Methods** | `dir(library)` | `ls("package:name")` |
| **Quick Argument Verification** | `help(func)` | `args(func)` |


## Current General Functions

### Geospatial and Trajectory

* **`reproject_to_UTM()`**: Takes in a Pandas GeoDataFrame object, checks various conditions to see if a UTM  projection is an appropriate choice for the GeoDataFrame, determines that specific UTM if it exists, and then returns the reprojected GeoDataFrame object.

* **`row_speed_calc()`**: Creates a new speed variable using the passed GeoDataFrame object's `geometry` and time data (`time_col`). By default, this procedure will calculate this new speed for each row by comparing that row's `geometry`/`time_col` values to the respective column's value in the previous row. If passed a column value to aggregate data by (`group`), then the new speed value for a given row will restrict calculation to the row's respective group value; this is important to avoid calculating a junk speed value that jumps from end of one specific route to the start of a separate route. 

* **`abnormal_row_speed()`**: Takes a GeoPandas GeoDataFrame object with `time_col` time column and `speed_col` speed column, determines if any entries of `speed_col` have magnitude exceeding or equal to `threshold`, and returns the geodataframe with aberrant entries removed. Note that the nature of this process means that every time an aberrant value is encountered, all of the successive row values for  `speed_col` must be recalculated.


### Data Engineering and Anomaly Detection

* **`canon_schema_invert()`**: Inverts a given dictionary schema and returns the result.

* **`canon_schema_translate_df()`**: Takes a dataframe object (`df`) and a dictionary of iterable values (`canonical_schema`), uses `canon_schema_invert()` to invert the key-value pairs of `canonical_schema`, and renames the columns of `df` based on the inverted schema.

* **`mad_thresh_nan()`**: Takes a dataframe object (`df`) of numerical dtypes, calculates the median absolute deviation (MAD) (`mad`) for each column, creates a mask that checks if every entry of `df` is within  the closed interval of the magnitude of `4*mad` centered on the column median (`master_med`), and then checks if the negation of that mask occurs across any value in that row. Returns a bool array of length corresponding to the number of rows of `df`. Note that any row containing a `NaN` value will be automatically marked as an aberration row. This returned array would be useful to apply as a conditional mask to "unselect" rows.


### Regex and Text Processing

* **`qck_cut()`**: Displays `re.split()` results for a single regular expression applied to a string. `Maxsplit` is by default 0 (which makes it inactive), `flags` is also 0 by default (which means no flags are present), and an optional parameter, `return_end`, is available as a boolean to return the back end of the cut only; `return_end` is set to `False` by default. Validates and processes regex patterns with flexible flag handling.

* **`qck_search()`**: Performs a search via `re.search()` using the regular expression `pattern` over the string `string`. Displays each group of string values that are isolated by the search; this corresponds to the function 'capturing' sections surrounded by parentheses (unless using `r"(?:...)"` regex syntax). Returns the group or groups of string values that result in the form of a `re.Match` type value if the search is successful or a `NoneType` object if it is not. The `re.Match` method `.groups()` can be applied to the output to easily view the resulting tuple of grouped strings. Validates and processes regex patterns with flexible flag handling.

* **`qck_multisplit()`**: Displays `re.split()` results for potentially lists of patterns and strings. Has an optional parameter that can be passed in order to keep track of multiple variables over the course of the function that outputs the information as a `Pandas DataFrame` object when the loops terminate; otherwise, will output a list of lists of the split string results or a single list of the split string results if pattern and string are strings. Validates and processes regex patterns with flexible flag handling.

* **`qck_findall()`**: Performs the pattern expression operations  `re.findall()`. If passed a list of patterns or a list of strings, will perform operation on all combinations of patterns and strings. Has an optional parameter that can be passed in order to keep track of multiple variables over the course of the function that outputs the information as a `Pandas DataFrame` object when the loops terminate; otherwise, will output various lists of lists, strings, and tuples based on how many capture groups the patterns have; and a list of strings or tuples results if pattern and string are strings. Validates and processes regex patterns with flexible flag handling.


### General Python Utilities

* **`is_hashable()`**: Takes an argument of a type object or iterable of objects and prints if it or its arguments are hashable. When called without an argument, defaults to testing a list of general Python types.
  


