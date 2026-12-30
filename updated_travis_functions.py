"""
Name:     Useful Functions
Purpose:  To serve as a reference for useful functions that I have computed before that I might
desire to use later.

Author:   Travis Asher

Created:  1/21/2018
Updated to Current Python: 6/9/26
Most Recent Update: 12/20/26
"""

import functools as funct
import operator as oper
import re

import geopandas as gpd
import numpy as np
import pandas as pd
import polars as pl




# %% Geospatial and Trajectory

def reproject_to_UTM(gdf, width_threshold = 6, equator_threshold = 0.5):
    """
    This function takes in a Pandas GeoDataFrame object and checks various conditions to see if 
    a UTM projection is an appropriate choice for the GeoDataFrame. If a UTM projection is to be 
    deemed appropriate for the input, then the function will determine that specific UTM and
    perform the reprojection onto the GeoDataFrame input.
    
    Parameters
    ----------
    gdf : gpd.GeoDataFrame
        A Pandas GeoDataFrame object that is to be reprojected.
    width_threshold : float, optional
        A float value that represents the maximum width allowed for the GeoDataFrame object in
        degrees of longitude. The default is 6.
    equator_threshold : float, optional
        A float value that represents the maximum span allowed for the GeoDataFrame object in
        degrees of latitude when crossing the equator. The default is 0.5.

    Returns
    -------
    reprojected_input : gpd.GeoDataFrame
        The reprojection of the input Pandas GeoDataFrame object.
    """
    # Restricts all inputs to either Pandas DataFrame objects or subclasses thereof
    if isinstance(gdf,pd.DataFrame):
        # Catches the single instance where `gdf` passes above but is unsuitable for our function
        if not isinstance(gdf,gpd.GeoDataFrame):
            raise TypeError("Please convert your Pandas DataFrame object into a GeoPandas"
                            " GeoDataFrame object.")
    # Eliminates all unacceptable input values
    else:
        raise TypeError("This function only accepts GeoPandas GeoDataFrame objects as input.")
    # We calculate our geodataframes bounding box. If certain conditions are met, our function will
    # raise an error. Our three conditions are (1: "width limit") spilling over the longitude line,
    # (2: "latitude limit") being too close to the poles, and (3: "equator gap") significantly
    # spanning both sides of the equator. Further defining (3), we have 2 further conditions to 
    # follow: if miny<0<maxy, then if (i) maxy - miny > threshold, OR (ii) [(miny < -0.25) AND
    # (maxy > 0.25)], our input is rejected from our function.
    minx, miny, maxx, maxy = gdf.total_bounds
    # 1: "width limit" check
    if maxx - minx > width_threshold:
        raise ValueError("The dataset cross-section is too wide for UTM. Please use a "
                         "continental equal-area projection instead.")
    # 2: "latitude limit" check
    if maxy > 84 or miny < -80:
        raise ValueError("The dataset lies too close to the absolute poles. Please use the"
                         " Universal Polar Stereographic Projection (UPS) instead.")
    # 3: "equator gap" check
    if miny < 0 < maxy:
        if maxy - miny > equator_threshold or (miny < -0.25 and maxy > 0.25):
            raise ValueError("The dataset significantly spans both sides of the equator, which"
                             " breaks UTM hemisphere math. To prevent massive distance "
                             "distortion, use a global equal-area grid or process each "
                             "hemisphere separately.")   
    # With the checks out of the way, we can now proceed
    center_lon = (minx+maxx)/2
    center_lat = (miny+maxy)/2
    zone_number = 1 + int(np.floor((180+center_lon)/6))
    direction = "N" if center_lat >= 0 else "S"
    print(f"Your GeoDataFrame should reproject to 'UTM Zone {zone_number}{direction}'. "
          "Converting to EPSG...\n")
    EPSG = f"EPSG:326{zone_number:02d}" if direction == "N" else f"EPSG:327{zone_number:02d}"    
    reprojected_input = gdf.to_crs(EPSG)
    print(f"Your new crs is `{EPSG}`.\n")
    return reprojected_input
# --- END FUNCTION ---------------------------------------------------------------------------



def row_speed_calc(geoframe, time_col = "timestamp", speed = "mph", group = None):
    """
    Creates a new speed variable using the passed GeoDataFrame object's geometry and time data
    (time_col). By default, this procedure will calculate this new speed for each row by comparing
    that row's geometry/time_col values to the respective column's value in the previous row. If
    passed a column value to aggregate data by (group), then the new speed value for a given row
    will restrict calculation to the row's respective group value; this is important to avoid
    calculating a junk speed value that jumps from end of one specific route to the start of a
    separate route.

    Parameters
    ----------
    geoframe : gpd.GeoDataFrame
        A GeoPandas GeoDataFrame object for which a speed column is to be calculated.
    time_col : str, optional
        The column name of `geoframe` that contains the time values for the GeoDataFrame. The
        default is "timestamp".
    speed : str, optional
        The desired units to use for the speed calculation. Accepted values are "m/s", 
        "meters/sec", "meters/second", "mps", "km/h", "km/hour", "kilometers/hour", "kmph", "kph",
        or "mph". The default is "mph".
    group : str, optional
        The column name of `geoframe` to group the speed calculation by. It is recommended that the
        route grouping values are passed here. The default is None.

    Returns
    -------
    geoframe : gpd.GeoDataFrame
        Returns the original geodataframe with added columns for change in distance (`delta_dist`),
        change in time (`delta_time`), and speed at a given point (row value) 
        (`speed_mps`, `speed_kmh`, or `speed_mph`).
    """
    if group is None:
        compare_geom = geoframe["geometry"].shift(1)
        compare_time = geoframe[time_col].shift(1)
    else:
        compare_geom = geoframe.groupby(group)["geometry"].shift(1)
        compare_time = geoframe.groupby(group)[time_col].shift(1)
    if speed in ["m/s", "meters/sec", "meters/second", "mps"]:
        time_conv_constant = 1
        speed_col_name = "speed_mps"
    elif speed in ["km/h", "km/hour", "kilometers/hour", "kmph", "kph"]:
        time_conv_constant = (1/1000) * (3600/1)
        speed_col_name = "speed_kmh"
    else:
        time_conv_constant = (1/1609.34) * (3600/1)
        speed_col_name = "speed_mph"
    # We build our single dictionary with multiple keys to unpack for `.assign()` later
    #   The benefit? Keys are string names (for definition)), and the values are raw series/lambda
    #   functions
    bulk_columns = {
        "delta_dist": geoframe.distance(compare_geom),
        "delta_time": (geoframe[time_col] - compare_time).dt.total_seconds(),
        speed_col_name: lambda frame: 
           (frame["delta_dist"]/frame["delta_time"])*time_conv_constant
        }
    # We use a dictionary unpacking to assign to each key their corresponding value
    geoframe = geoframe.assign(**bulk_columns)
    return geoframe
# --- END FUNCTION ---------------------------------------------------------------------------



def abnormal_row_speed(gdf, threshold=100, time_col = "timestamp", speed_col= "speed_mph", 
                       group = None):
    """
    Takes a GeoPandas GeoDataFrame object with `time_col` time column and `speed_col` speed column,
    determines if any entries of `speed_col` have magnitude exceeding or equal to `threshold`, and 
    returns the geodataframe with aberrant entries removed. Note that the nature of this process
    means that every time an aberrant value is encountered, all of the successive row values for 
    `speed_col` must be recalculated.

    Parameters
    ----------
    gdf : gpd.GeoDataFrame
        A GeoPandas GeoDataFrame object containing a speed column for which it is desired to remove
        values whose magnitude exceeds a given threshold value.
    threshold : int or float, optional
        The value of the magnitude a speed value must be to be considered aberrant. The default 
        is 100.
    time_col : str, optional
        The column name of `gdf` that contains the time values for the GeoDataFrame. The default 
        is "timestamp". 
    speed_col : str, optional
        The column name of `gdf` that contains the speed values for the GeoDataFrame. The default 
        is "speed_mph".
    group : str, optional
        The column name of `gdf` to group the speed calculation by. It is recommended that the
        route grouping values are passed here. The default is None.

    Returns
    -------
    gdf : gpd.GeoDataFrame
        Returns an updated GeoDataFrame with aberrant calculated speed values removed and every 
        subsequent post-aberration speed values (constrained by `group`, if passed) recalculated.
    abnormal_row_index : list
        Returns a list of the index of the row values where aberrant speeds were observed.
    """
    abs_thresh = np.abs(threshold)
    # 1. Initialize a clean, flat list to serve as your permanent audit log
    abnormal_row_index = []
    # 2. Establish your initial search array of target anomalies
    current_abnormal_index = gdf.index[gdf[speed_col].abs() >= abs_thresh].astype(int).tolist()
    k = 0
    # 3. Enter the recursive patching loop
    while len(current_abnormal_index) > 0:
        # Isolate and log ONLY the very first tracking point breaching the limit
        first_aberration = current_abnormal_index[0]
        abnormal_row_index.append(first_aberration)
        
        # Drop the first aberration from the active table workspace cleanly
        gdf = gdf.drop(index=first_aberration)
        
        # Recompute the relative step links (the next row automatically looks back to the old
        # point)
        
        
        if group is None:
            compare_geom = gdf["geometry"].shift(1)
            compare_time = gdf[time_col].shift(1)
        else:
            compare_geom = gdf.groupby(group)["geometry"].shift(1)
            compare_time = gdf.groupby(group)[time_col].shift(1)
        
        gdf = gdf.assign(
            delta_dist = gdf.distance(compare_geom), 
            delta_time = (gdf[time_col] - compare_time).dt.total_seconds(), 
            **{speed_col: lambda df: ((df["delta_dist"] / df["delta_time"]) 
                                      * (1 / 1609.34) * (3600 / 1))}
        )
        
        k += 1
        # Refresh the scan array to verify if any domino tracking points fail the new bridge math
        current_abnormal_index = gdf.index[gdf[speed_col].abs() >= abs_thresh].astype(int).tolist()
        
        # Safety breakout wall
        if k > 50:
            print("Loop aborted: Infinite cascade loop detected.")
            break
        
    return gdf, abnormal_row_index
# --- END FUNCTION ---------------------------------------------------------------------------



# %% Data Engineering and Anomaly Detection

def canon_schema_invert(canonical_schema):
    """
    Takes a dictionary as input and returns the inverted schema.

    Parameters
    ----------
    canonical_schema : dict
        A dictionary mapping canonical column names (keys) to iterables of alias names (values),
        e.g., {"user_id": ["uid", "id"]}.

    Returns
    -------
    flat_rename_map : dict
        Returns the passed dictionary with its iterable values as keys and its keys as values.
    """
    flat_rename_map = {}
    for canonical_key, aliases in canonical_schema.items():
        if isinstance(aliases, str): 
            aliases = [aliases]
        for alias in aliases:
            flat_rename_map[alias] = canonical_key  
    return flat_rename_map
# --- END FUNCTION ---------------------------------------------------------------------------



def canon_schema_translate_df(df, canonical_schema):
    """
    Takes a dataframe object (`df`) and a dictionary of iterable values (`canonical_schema`), uses
    `canon_schema_invert()` to invert the key-value pairs of `canonical_schema`, and renames the
    columns of `df` based on the inverted schema.
    
    Parameters
    ----------
    df : pd.DataFrame or pl.DataFrame
        A dataframe object with column names that all lie within the iterable values of one of the 
        passed dictionary keys.
    canonical_schema : dict
        A dictionary of iterable values whose keys are the canonical column name values.

    Returns
    -------
    pd.DataFrame or pl.DataFrame
        Returns the original dataframe `df` with columns renamed to the canonical schema.
    """
    if not isinstance(df, (pd.DataFrame, pl.DataFrame)):
        raise TypeError("Function only accepts Pandas or Polars DataFrame type objects as input.")
    flat_rename_map = canon_schema_invert(canonical_schema)
    if isinstance(df, pd.DataFrame):
        return df.rename(columns=flat_rename_map)
    elif isinstance(df, pl.DataFrame):
        return df.rename(flat_rename_map, strict=False)
# --- END FUNCTION ---------------------------------------------------------------------------



def mad_thresh_nan(df):
    """
    Takes a dataframe object (`df`) of numerical dtypes, calculates the median absolute deviation
    (MAD) (`mad`) for each column, creates a mask that checks if every entry of `df` is within 
    the closed interval of the magnitude of `4*mad` centered on the column median (`master_med`),
    and then checks if the negation of that mask occurs across any value in that row. Returns a
    bool array of length corresponding to the number of rows of `df`. Note that any row containing
    a `NaN` value will be automatically marked as an aberration row. This returned array would be
    useful to apply as a conditional mask to "unselect" rows.
    
    Parameters
    ----------
    df : pd.DataFrame or pl.DataFrame of numerical dtypes
        A dataframe `df` whose columns are all of numerical type.

    Returns
    -------
    aberration_check : bool array
        A boolean array indicating whether or not the row contains a value that lies outside of
        the 4*MAD threshold.
    """
    arr = np.asarray(df)
    if not np.issubdtype(arr.dtype, np.number):
        raise TypeError("Calculations can only be performed on numeric data types.")
    # Calculation of `np.nanmedian` across `axis=0` corresponds to calculating over columns
    master_med = np.nanmedian(arr, axis=0)
    abs_dist = np.abs(arr - master_med)
    mad = np.nanmedian(abs_dist, axis=0)
    thresh_interval = (master_med - 4*mad, master_med + 4*mad)
    low, high = thresh_interval
    mask = (arr >= low) & (arr <= high)
    # Application of `~mask` across `axis=1` corresponds to calculating across rows
    aberration_check = (~mask).any(axis=1)
    return aberration_check
# --- END FUNCTION ---------------------------------------------------------------------------



# %% Regex and Text Processing

def qck_cut(pattern, string, maxsplit = 0, flags = 0, return_end = False):
    """
    Displays `re.split()` results for a single regular expression applied to a string. `Maxsplit` 
    is by default 0 (which makes it inactive), `flags` is also 0 by default (which means no flags 
    are present), and an optional parameter, `return_end`, is available as a boolean to return the
    back end of the cut only; 'return_end' is set to `False` by default. Validates and processes
    regex patterns with flexible flag handling.

    Parameters
    ----------
    pattern : str
        A regular expression
    string : str
        A string to be parsed
    maxsplit : int, optional
        An integer that indicates the max number of splits that can occur. The default is 0.
    flags : int, str, re.RegexFlag, or list/tuple, optional
        Regex modifiers. Accepts native flags, friendly strings (e.g., 'i', 're.M'), 
        or collections of them; very flexible. Defaults to 0.
    return_end : bool, optional
        Optional boolean selection to return just the final part of the split string. The default 
        is False.

    Returns
    -------
    list of str or str
        Returns a list of string objects that represent what remains from the .split() operation. 
        If `return_end` is `True`, returns only the last value in the list instead.

    Notes:
    ------
    When a list of flags is provided, the function converts them into a single 
    piped sequence using `functools.reduce` and `operator.or_`. 
    
    The `.reduce()` method works by applying the passed function recursively across the list 
    elements until a single, combined `re.RegexFlag` bitmask remains. 
    
    The passed function, `.oper.or_` works by taking two arguments, `a` and `b`, and combining 
    them using the bitwise OR operator (`a | b`).
    """
    # --- Flag Handling -----------------------------------------------
    if flags != 0:
        # Indicates the `flags` parameter was passed an argument
        reg_flag = r"(?i)^(?:re\.)?([ailmsux])$"
        ailmsux = ['A', 'I', 'L', 'M', 'S', 'U', 'X']
        ailmsux_re = [re.ASCII, re.IGNORECASE, re.LOCALE, re.MULTILINE, re.DOTALL, re.UNICODE,
                      re.VERBOSE]
        ailmsux_dict = dict(zip(ailmsux, ailmsux_re))
        
        # 1. Handle a list/tuple collection
        if isinstance(flags, (list,tuple)):
            # Checks to see if all elements of passed flags list are of the correct type
            flag_truth = [
                True if isinstance(elmt, re.RegexFlag) else bool(re.search(reg_flag, str(elmt)))
                for elmt in flags
                ]
            
            if not all(flag_truth):
                raise TypeError(
                    "'flags' collection elements must be re.RegexFlag objects or valid "
                    "flag strings."
                    )
        
            # Helper to safely clean strings or pass through re.RegexFlag objects
            coerced_flags = []
            for elmt in flags:
                if isinstance(elmt, re.RegexFlag):
                    coerced_flags.append(elmt)
                else:
                    elmt_split = elmt.split(sep=".")
                    elmt_flag_val = elmt_split[-1].upper()
                    coerced_flags.append(ailmsux_dict[elmt_flag_val])
            # Lock out mutually exclusive combinations before reducing
            if (
                (re.ASCII in coerced_flags and re.UNICODE in coerced_flags) or 
                (re.ASCII in coerced_flags and re.LOCALE in coerced_flags)
            ):
                raise ValueError("Incompatible flag combinations detected.")

            flags = funct.reduce(oper.or_, coerced_flags)
                    
        # 2. Handle a single string flag input (e.g., "re.I" or "x")
        elif isinstance(flags, str):
            if not bool(re.search(reg_flag, str(flags))):
                raise TypeError(
                    "String input for flags must be a single character in [ailmsux] or of the "
                    "form 're.~'"
                    )
                
            flag_split = flags.split(sep=".")
            flag_val = flag_split[-1].upper()
            flags = ailmsux_dict[flag_val]
                    
        # 3. Handle a single re.RegexFlag object
        elif isinstance(flags, re.RegexFlag):
            pass
        
        # 4. Handle all other data types
        else:
            raise TypeError(
                "`flags` variable only accepts re.RegexFlag, valid strings, or lists/tuples of "
                "the preceding."
                )
        
    # --- Core Engine Execution -----------------------------------------------        
    result = re.split(pattern, string, maxsplit = maxsplit, flags = flags)
    amount = len(result)
    print(f"\nPattern: '{pattern}' | String: '{string}'\n  -->  \n")
    for i in list(range(0,amount)):
        print(f"Index[{i}]: {result[i]} \n")
    return result if not return_end else result[-1]
# --- END FUNCTION ---------------------------------------------------------------------------



def qck_search(pattern, string, flags = 0):
    """
    Performs a search via `re.search()` using the regular expression `pattern` over the string
    `string`. Displays each group of string values that are isolated by the search; this 
    corresponds to the function 'capturing' sections surrounded by parentheses (unless using
    r"(?:...") regex syntax). Returns the group or groups of string values that result in the form 
    of a re.Match type value if the search is successful or a `NoneType` object if it is not. The
    re.Match method `.groups()` can be applied to the output to easily view the resulting tuple of
    grouped strings. Validates and processes regex patterns with flexible flag handling.

    Parameters
    ----------
    pattern : str
        The regular expression pattern to compile.
    string : str
        The target string to search.
    flags : int, str, re.RegexFlag, or list/tuple, optional
        Regex modifiers. Accepts native flags, friendly strings (e.g., 'i', 're.M'), 
        or collections of them; very flexible. Defaults to 0.

    Returns
    -------
    result : re.Match or NoneType
        Returns a re.Match object if successful or a NoneType object if it fails

    Notes:
    ------
    When a list of flags is provided, the function converts them into a single 
    piped sequence using `functools.reduce` and `operator.or_`. 
    
    The `.reduce()` method works by applying the passed function recursively across the list 
    elements until a single, combined `re.RegexFlag` bitmask remains. 
    
    The passed function, `.oper.or_` works by taking two arguments, `a` and `b`, and combining 
    them using the bitwise OR operator (`a | b`).
    """
    # --- Flag Handling -----------------------------------------------
    if flags != 0:
        # Indicates the `flags` parameter was passed an argument
        reg_flag = r"(?i)^(?:re\.)?([ailmsux])$"
        ailmsux = ['A', 'I', 'L', 'M', 'S', 'U', 'X']
        ailmsux_re = [re.ASCII, re.IGNORECASE , re.LOCALE, re.MULTILINE, re.DOTALL, re.UNICODE,
                      re.VERBOSE]
        ailmsux_dict = dict(zip(ailmsux, ailmsux_re))
        
        # 1. Handle a list/tuple collection
        if isinstance(flags, (list,tuple)):
            # Checks to see if all elements of passed flags list are of the correct type
            flag_truth = [
                True if isinstance(elmt, re.RegexFlag) else bool(re.search(reg_flag, str(elmt)))
                for elmt in flags
                ]
            
            if not all(flag_truth):
                raise TypeError(
                    "'flags` collection elements must be re.RegexFlag objects or valid "
                    "flag strings."
                    )
        
            # Helper to safely clean strings or pass through re.RegexFlag objects
            coerced_flags = []
            for elmt in flags:
                if isinstance(elmt, re.RegexFlag):
                    coerced_flags.append(elmt)
                else:
                    elmt_split = elmt.split(sep=".")
                    elmt_flag_val = elmt_split[-1].upper()
                    coerced_flags.append(ailmsux_dict[elmt_flag_val])
            # Lock out mutually exclusive combinations before reducing
            if (
                (re.ASCII in coerced_flags and re.UNICODE in coerced_flags) or 
                (re.ASCII in coerced_flags and re.LOCALE in coerced_flags)
            ):
                raise ValueError("Incompatible flag combinations detected.")

            flags = funct.reduce(oper.or_, coerced_flags)
                    
        # 2. Handle a single string flag input (e.g., "re.I" or "x")
        elif isinstance(flags, str):
            if not bool(re.search(reg_flag, str(flags))):
                raise TypeError(
                    "String input for flags must be a single character in [ailmsux] or of the "
                    "form 're.~'"
                    )
                
            flag_split = flags.split(sep=".")
            flag_val = flag_split[-1].upper()
            flags = ailmsux_dict[flag_val]
                    
        # 3. Handle a single re.RegexFlag object
        elif isinstance(flags, re.RegexFlag):
            pass
        
        # 4. Handle all other data types
        else:
            raise TypeError(
                "`flags` variable only accepts re.RegexFlag, valid strings, or lists/tuples of "
                "the preceding."
                )

    # --- Core Engine Execution -----------------------------------------------
    result = re.search(pattern, string, flags = flags)
    
    # If regex finds nothing, it returns None.
    if result is None:
        print(f"\nPattern: '{pattern}' | String: '{string}'\n  -->  NO MATCH FOUND\n")
        return None
        
    # The method `.groups()` will extract the actual tuple of the captured parenthesis sections
    captured_groups = result.groups()
    amount = len(captured_groups)
    
    print(f"\nPattern: '{pattern}' | String: '{string}'\n  -->  \n")
    for i in list(range(0, amount)):
        print(f"Group[{i+1}]: {captured_groups[i]} \n") # Groups start counting at 1
        
    return result
# --- END FUNCTION ---------------------------------------------------------------------------



def qck_multisplit(pattern, string, maxsplit = 0, flags = 0, track = False):
    """
    Displays re.split() results for potentially lists of patterns and strings. Has an optional
    parameter that can be passed in order to keep track of multiple variables over the course of 
    the function that outputs the information as a Pandas DataFrame object when the loops 
    terminate; otherwise, will output a list of lists of the split string results or a single list 
    of the split string results if pattern and string are strings.  Validates and processes regex
    patterns with flexible flag handling.

    Parameters
    ----------
    pattern : str or list/tuple of str
        The regular expression pattern(s) to compile and split by.
    string : str or list/tuple of str
        The target string(s) to execute the split operations over.
    maxsplit : int, optional
        An integer that indicates the max number of splits that can occur. The default is 0.
    flags : int, str, re.RegexFlag, or list/tuple, optional
        Regex modifiers. Accepts native flags, friendly strings (e.g., 'i', 're.M'), 
        or collections of them; very flexible. Defaults to 0.
    track : bool, optional
        A boolean value that indicates whether or not you want to keep track of pattern_idx, 
        pattern, string_idx, string, num_pieces, amount, and split_results for all combinations 
        of patterns and strings as a Pandas DataFrame object and have it as a return output. 
        Defaults to False.
        
    Returns
    -------
    result : Pandas DataFrame, list of list of str, list of str
        If track is set to True, function will output tracked values in a Pandas DataFrame.
        Otherwise, will output a list of lists of strings if either pattern or string are a list 
        or a single list of strings if both pattern and string are single strings.

    Notes:
    ------
    When a list of flags is provided, the function converts them into a single 
    piped sequence using `functools.reduce` and `operator.or_`. 
    
    The `.reduce()` method works by applying the passed function recursively across the list 
    elements until a single, combined `re.RegexFlag` bitmask remains. 
    
    The passed function, `.oper.or_` works by taking two arguments, `a` and `b`, and combining 
    them using the bitwise OR operator (`a | b`).
    """
    # --- Flag Handling -----------------------------------------------
    if flags != 0:
        # Indicates the `flags` parameter was passed an argument
        reg_flag = r"(?i)^(?:re\.)?([ailmsux])$"
        ailmsux = ['A', 'I', 'L', 'M', 'S', 'U', 'X']
        ailmsux_re = [re.ASCII, re.IGNORECASE, re.LOCALE, re.MULTILINE, re.DOTALL, re.UNICODE,
                      re.VERBOSE]
        ailmsux_dict = dict(zip(ailmsux, ailmsux_re))
        
        # 1. Handle a list/tuple collection
        if isinstance(flags, (list,tuple)):
            # Checks to see if all elements of passed flags list are of the correct type
            flag_truth = [
                True if isinstance(elmt, re.RegexFlag) else bool(re.search(reg_flag, str(elmt)))
                for elmt in flags
                ]
            
            if not all(flag_truth):
                raise TypeError(
                    "'flags` collection elements must be re.RegexFlag objects or valid "
                    "flag strings."
                    )
        
            # Helper to safely clean strings or pass through re.RegexFlag objects
            coerced_flags = []
            for elmt in flags:
                if isinstance(elmt, re.RegexFlag):
                    coerced_flags.append(elmt)
                else:
                    elmt_split = elmt.split(sep=".")
                    elmt_flag_val = elmt_split[-1].upper()
                    coerced_flags.append(ailmsux_dict[elmt_flag_val])
            # Lock out mutually exclusive combinations before reducing
            if (
                (re.ASCII in coerced_flags and re.UNICODE in coerced_flags) or 
                (re.ASCII in coerced_flags and re.LOCALE in coerced_flags)
            ):
                raise ValueError("Incompatible flag combinations detected.")

            flags = funct.reduce(oper.or_, coerced_flags)
                    
        # 2. Handle a single string flag input (e.g., "re.I" or "x")
        elif isinstance(flags, str):
            if not bool(re.search(reg_flag, str(flags))):
                raise TypeError(
                    "String input for flags must be a single character in [ailmsux] or of the "
                    "form 're.~'"
                    )
                
            flag_split = flags.split(sep=".")
            flag_val = flag_split[-1].upper()
            flags = ailmsux_dict[flag_val]
                    
        # 3. Handle a single re.RegexFlag object
        elif isinstance(flags, re.RegexFlag):
            pass
        
        # 4. Handle all other data types
        else:
            raise TypeError(
                "`flags` variable only accepts re.RegexFlag, valid strings, or lists/tuples of "
                "the preceding."
                )

    # --- Tracking DataFrame Setup --------------------------------------------   
    tracking_data = [] if track else None
    
    # --- Core Engine Execution -----------------------------------------------
    # If either pattern or string are passed as a single string, we wrap them in a list to make 
    # the code universal
    patterns = [pattern] if isinstance(pattern, str) else pattern
    strings = [string] if isinstance(string, str) else string
    # Run the matrix extraction
    for p_idx, p in enumerate(patterns):
        for s_idx, s in enumerate(strings):
            result = re.split(p, s, maxsplit = maxsplit, flags = flags)
            amount = len(result)
            
            print(f"\nPattern: '{p}' | String: '{s}'\n  -->  \n")
            for i in range(amount):
                print(f"Index[{i}]: {result[i]} \n")
                
            # If track = True, we update the tracking_data each loop
            if track:
                tracking_data.append({
                    "pattern_idx": p_idx,
                    "pattern": p,
                    "string_idx": s_idx,
                    "string": s,
                    "num_pieces": amount,
                    "split_results": result
                    })
                
    # --- Smart Return Logic --------------------------------------------------
    if track:
        df_tracking = pd.DataFrame(tracking_data)
        return df_tracking
        
    # If the original inputs were just plain single strings, return a single direct list
    if isinstance(pattern, str) and isinstance(string, str):
        return result
        
    # Default case: return a clean list of lists containing all the split arrays from the run
    return [re.split(p, s, maxsplit=maxsplit, flags=flags) for p in patterns for s in strings]
# --- END FUNCTION ---------------------------------------------------------------------------



def qck_findall(pattern, string, flags = 0, track = False, suppress = False):
    """
    Performs the pattern expression operations  're.findall()'. If passed a list of patterns or a
    list of strings, will perform operation on all combinations of patterns and strings. Has an
    optional parameter that can be passed in order to keep track of multiple variables over the
    course of the function that outputs the information as a Pandas DataFrame object when the 
    loops terminate; otherwise, will output various lists of lists, strings, and tuples based on 
    how many capture groups the patterns have; and a list of strings or tuples results if pattern 
    and string are strings. By default will print the result of each iteration of `re.findall()`
    onto the console; this output can be disabled by an optional parameter. Validates and
    processes regex patterns with flexible flag handling.

    Parameters
    ----------
    pattern : str or list/tuple of str
        The regular expression pattern(s) to compile and search by.
    string : str or list/tuple of str
        The target string(s) to execute the search operations over.
    flags : int, str, re.RegexFlag, or list/tuple, optional
        Regex modifiers. Accepts native flags, friendly strings (e.g., 'i', 're.M'), 
        or collections of them; very flexible. Defaults to 0.
    track : bool, optional
        A boolean value that indicates whether or not you want to keep track of pattern_idx, 
        pattern, string_idx, string, num_matches, and find_results for all combinations of 
        patterns and strings as a Pandas DataFrame object and have it as a return output. 
        Defaults to False.
    suppress : bool, optional
        A boolean value that is used to indicate whether you want to suppress the result of each
        iteration of `re.findall()` being printed to the console.
        Defaults to False.

    Returns
    -------
    result : pandas.DataFrame or list of str or list of tuple or list of list
        - If `track=True`: Returns a consolidated pandas DataFrame.
        - If `track=False` (Single Input): Returns a list of strings, or a list of tuples 
          if multiple capture groups are present in the pattern.
        - If `track=False` (Multi-Input Matrix): Returns a 2D nested list containing 
          lists of strings, lists of tuples, or trivial/degenerate lists for unmatched runs.

    Notes:
    ------
    When a list of flags is provided, the function converts them into a single 
    piped sequence using `functools.reduce` and `operator.or_`. 
    
    The `.reduce()` method works by applying the passed function recursively across the list 
    elements until a single, combined `re.RegexFlag` bitmask remains. 
    
    The passed function, `.oper.or_` works by taking two arguments, `a` and `b`, and combining 
    them using the bitwise OR operator (`a | b`).
    """
    # --- Flag Handling -----------------------------------------------
    if flags != 0:
        # Indicates the `flags` parameter was passed an argument
        reg_flag = r"(?i)^(?:re\.)?([ailmsux])$"
        ailmsux = ['A', 'I', 'L', 'M', 'S', 'U', 'X']
        ailmsux_re = [re.ASCII,re.IGNORECASE,re.LOCALE,re.MULTILINE,re.DOTALL,re.UNICODE,re.VERBOSE]
        ailmsux_dict = dict(zip(ailmsux, ailmsux_re))
        
        # 1. Handle a list/tuple collection
        if isinstance(flags, (list,tuple)):
            # Checks to see if all elements of passed flags list are of the correct type
            flag_truth = [
                True if isinstance(elmt, re.RegexFlag) else bool(re.search(reg_flag, str(elmt)))
                for elmt in flags
                ]
            
            if not all(flag_truth):
                raise TypeError(
                    "'flags` collection elements must be re.RegexFlag objects or valid "
                    "flag strings."
                    )
        
            # Helper to safely clean strings or pass through re.RegexFlag objects
            coerced_flags = []
            for elmt in flags:
                if isinstance(elmt, re.RegexFlag):
                    coerced_flags.append(elmt)
                else:
                    elmt_split = elmt.split(sep=".")
                    elmt_flag_val = elmt_split[-1].upper()
                    coerced_flags.append(ailmsux_dict[elmt_flag_val])
            # Lock out mutually exclusive combinations before reducing
            if (
                (re.ASCII in coerced_flags and re.UNICODE in coerced_flags) or 
                (re.ASCII in coerced_flags and re.LOCALE in coerced_flags)
            ):
                raise ValueError("Incompatible flag combinations detected.")

            flags = funct.reduce(oper.or_, coerced_flags)
                    
        # 2. Handle a single string flag input (e.g., "re.I" or "x")
        elif isinstance(flags, str):
            if not bool(re.search(reg_flag, str(flags))):
                raise TypeError(
                    "String input for flags must be a single character in [ailmsux] or of the "
                    "form 're.~'"
                    )
                
            flag_split = flags.split(sep=".")
            flag_val = flag_split[-1].upper()
            flags = ailmsux_dict[flag_val]
                    
        # 3. Handle a single re.RegexFlag object
        elif isinstance(flags, re.RegexFlag):
            pass
        
        # 4. Handle all other data types
        else:
            raise TypeError(
                "`flags` variable only accepts re.RegexFlag, valid strings, or lists/tuples of "
                "the preceding."
                )
    
    # --- Tracking DataFrame Setup --------------------------------------------   
    tracking_data = [] if track else None
    
    # --- Core Engine Execution -----------------------------------------------
    # If either pattern or string are passed as a single string, we wrap them in a list to make 
    # the code universal
    patterns = [pattern] if isinstance(pattern, str) else pattern
    strings = [string] if isinstance(string, str) else string
    # Run the matrix extraction
    for p_idx, p in enumerate(patterns):
        for s_idx, s in enumerate(strings):
            result = re.findall(p, s, flags = flags)
            
            # If suppress is not set to True, procedural steps will be printed
            if not suppress:
                print(f"Pattern: '{p}' | String: '{s}'\n  -->  {result}\n")

            # If track = True, we update the tracking_data each loop
            if track:
                tracking_data.append({
                    "pattern_idx": p_idx,
                    "pattern": p,
                    "string_idx": s_idx,
                    "string": s,
                    "num_matches": len(result),  # Can be 0!
                    "find_results": result
                    })

    # --- Smart Return Logic --------------------------------------------------
    if track:
        df_tracking = pd.DataFrame(tracking_data)
        return df_tracking
        
    # If the original inputs were just plain single strings, return a single direct list
    if isinstance(pattern, str) and isinstance(string, str):
        return result
        
    # Default case: return a clean list of lists containing all the match lists from the run
    return [re.findall(p, s, flags = flags) for p in patterns for s in strings]
# --- END FUNCTION ---------------------------------------------------------------------------



# %% General Python Utilities

def is_hashable(input_types="Example"):
    """
    Takes an argument of a type object or iterable of objects and prints if it or its arguments 
    are hashable. When called without an argument, defaults to testing a list of general Python
    types.

    Parameters
    ----------
    input_types : type, optional
        An object of type `type` or a list of objects of type `type`. The default is "Example",
        which triggers the function to take on a list of general Python types as its argument.

    Returns
    -------
    None.
    """
    # The default input is a list of basic Python types
    if input_types == "Example":
        input_types = [
            str, bytes, bytearray, int, float, complex,
            list, tuple, bool, dict, set, frozenset, type(None)
        ]
        
    # Tries to compute the length of the input argument. If it is a single type object, this will
    # fail, and then the input will be placed into a singleton list.
    try:
        len(input_types)
    except TypeError:
        input_types = [input_types]
        
    # Checks to see if all entries of `input_types` are of the `type` type. If this fails, an
    #  error will be raised. The edge case of an empty list or tuple is filtered out by the first
    #  conditional statement.
    if not input_types or not all(isinstance(i, type) for i in input_types):
        raise TypeError("Function only accepts `type` type objects as input.")    
        
    hash_word = "a hashable type"
    max_label = max(len(f"'{x}'") for x in input_types)
    
    for entry in input_types:
        label_is = f"'{entry}'"
        label_not = f"'{entry}' is"
        if getattr(entry, "__hash__", None) is None:
            print(f"{label_not:-<{max_label+5}}> NOT <{hash_word:->{len(hash_word)+2}}.")
        else:
            print(f"{label_is:-<{max_label+5}}> IS <{hash_word:->{len(hash_word)+2}}.")
# --- END FUNCTION ---------------------------------------------------------------------------