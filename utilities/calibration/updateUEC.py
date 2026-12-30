"""
Script to update UEC (Utility Expression Calculator) files from calibration workbooks.
Converts calibration data from Excel workbooks and updates UEC model files.
"""

import sys
import argparse
from pathlib import Path
from openpyxl import load_workbook
# import xlrd
from xlrd import open_workbook
# from xlwt import easyxf
from xlutils.copy import copy as xl_copy
import shutil


# Configuration --------------------------------
CALIB_DIR = Path("M:/Development/Travel Model One/Calibration/Version 1.7")

# UEC_DIR = Path("X:/travel-model-one-tm1.7_calibration/model-files/model")
UEC_DIR = Path("E:/GitHub/travel-model-one-tm1.7_calibration/model-files/model")
BOX_DIR = Path("E:/Box/Modeling and Surveys/Development/Travel Model 1.7/Calibration/workbooks_TM1.7")


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description='Update UEC files from calibration workbooks'
    )
    parser.add_argument('submodel', type=str, 
                        choices = ['DestinationChoice', 'AutomobileOwnership', 
                                   'TourModeChoice', "StopFrequency", 'TripModeChoice', 'CoordinatedDailyActivityPattern', "INMF"  ],
                       help='Submodel name (e.g., DestinationChoice, AutomobileOwnership)')
    parser.add_argument('version', type=str,
                       help='Version string')
    
    args = parser.parse_args()
    return args.submodel, args.version


def get_config(submodel, version):
    """Get configuration based on submodel type."""
    
    if submodel == "DestinationChoice":
        # Note: includes UsualWorkAndSchoolLocation AND NonWorkDestinationChoice
        # so the workbook numbers need to be in sync
        uec_src_workbook = UEC_DIR / "TM1.6.1 version" / "DestinationChoice_TM1.6.1.xls"
        usual_work_school = (
        CALIB_DIR / "01 Usual Work and School Location"
        / f"01_UsualWorkAndSchoolLocation_2023_{version}.xlsx",
        {
            "work": ("calibration", 4, 4, 8),
            "work_county": ("calibration", 10, 4, 13),
            "university": ("calibration", 16, 4, 8),
            "highschool": ("calibration", 33, 4, 8),
            "gradeschool": ("calibration", 34, 4, 8),
        },
        {
            "work": [("Work", 7, 22, 26)],
            "work_county": [("Work", 7, 38, 47)],
            "university": [("University", 7, 12, 16)],
            "highschool": [("HighSchool", 7, 12, 16)],
            "gradeschool": [("GradeSchool", 7, 12, 16)],
        },
    )

        nonwork_destination = (
            CALIB_DIR / "09 Non-Work Destination Choice"
            / f"09_NonWorkDestinationChoice_2023_{version}.xlsx",
            {
                "escort1": ("calibration", 5, 4, 8),
                "escort2": ("calibration", 5, 4, 8),
                "shopping": ("calibration", 17, 4, 8),
                "maint": ("calibration", 29, 4, 8),
                "eatout": ("calibration", 41, 4, 8),
                "social": ("calibration", 53, 4, 8),
                "discr": ("calibration", 65, 4, 8),
                "atwork": ("calibration", 77, 4, 8),
            },
            {
                "escort1": [("EscortKids", 7, 12, 16)],
                "escort2": [("EscortNoKids", 7, 12, 16)],
                "shopping": [("Shopping", 7, 12, 16)],
                "maint": [("OthMaint", 7, 12, 16)],
                "eatout": [("EatOut", 7, 12, 16)],
                "social": [("Social", 7, 12, 16)],
                "discr": [("OthDiscr", 7, 12, 16)],
                "atwork": [("WorkBased", 7, 12, 16)],
            },
        )
        return uec_src_workbook, [usual_work_school, nonwork_destination]

    elif submodel == "AutomobileOwnership":
        calib_workbook = CALIB_DIR / "02 Automobile Ownership" / f"02_AutoOwnership_2023_{version}.xlsx"
        uec_src_workbook = UEC_DIR / "TM1.6.1 version" / "AutoOwnership_TM1.6.1.xls"
        
        # sheet, column, startRow, endRow
        copy_src = {
            "1_car_a":    ("calibration", 4, 18, 19),
            "2_cars_a":   ("calibration", 5, 18, 19),
            "3_cars_a":   ("calibration", 6, 18, 19),
            "4+_cars_a":  ("calibration", 7, 18, 19),
            "1_car_b":    ("calibration", 4, 24, 27),
            "2_cars_b":   ("calibration", 5, 24, 27),
            "3_cars_b":   ("calibration", 6, 24, 27),
            "4+_cars_b":  ("calibration", 7, 24, 27),
            "1_car_sc":   ("calibration", 4, 21, 21),
            "2_cars_sc":  ("calibration", 5, 21, 21),
            "3_cars_sc":  ("calibration", 6, 21, 21),
            "4+_cars_sc": ("calibration", 7, 21, 21),
        }
        
        copy_dst = {
            "1_car_a":    [("Auto ownership",  8, 53, 54),
                          ("Auto ownership",  9, 53, 54)],
            "2_cars_a":   [("Auto ownership", 10, 53, 54),
                          ("Auto ownership", 11, 53, 54),
                          ("Auto ownership", 12, 53, 54)],
            "3_cars_a":   [("Auto ownership", 13, 53, 54),
                          ("Auto ownership", 14, 53, 54),
                          ("Auto ownership", 15, 53, 54),
                          ("Auto ownership", 16, 53, 54)],
            "4+_cars_a":  [("Auto ownership", 17, 53, 54)],
            "1_car_b":    [("Auto ownership",  8, 55, 58),
                          ("Auto ownership",  9, 55, 58)],
            "2_cars_b":   [("Auto ownership", 10, 55, 58),
                          ("Auto ownership", 11, 55, 58),
                          ("Auto ownership", 12, 55, 58)],
            "3_cars_b":   [("Auto ownership", 13, 55, 58),
                          ("Auto ownership", 14, 55, 58),
                          ("Auto ownership", 15, 55, 58),
                          ("Auto ownership", 16, 55, 58)],
            "4+_cars_b":  [("Auto ownership", 17, 55, 58)],
            "1_car_sc":   [("Auto ownership",  8, 59, 59),
                          ("Auto ownership",  9, 59, 59)],
            "2_cars_sc":  [("Auto ownership", 10, 59, 59),
                          ("Auto ownership", 11, 59, 59),
                          ("Auto ownership", 12, 59, 59)],
            "3_cars_sc":  [("Auto ownership", 13, 59, 59),
                          ("Auto ownership", 14, 59, 59),
                          ("Auto ownership", 15, 59, 59),
                          ("Auto ownership", 16, 59, 59)],
            "4+_cars_sc": [("Auto ownership", 17, 59, 59)],
        }
        
    elif submodel == "CoordinatedDailyActivityPattern":
        calib_workbook = CALIB_DIR / "04 Coordinated Daily Activity Pattern" / f"04_CoordinatedDailyActivityPattern_2023_{version}.xlsx"
        uec_src_workbook = UEC_DIR / "TM1.6.1 version" / "CoordinatedDailyActivityPattern_TM1.6.1.xls"

        # sheet, column, startRow, endRow
        # Leaving university student as well as children < 18 unchanged
        copy_src = {
            "Mandatory_a":   ("calibration", 13, 31, 32),
            "Mandatory_b":       ("calibration",13, 34, 35),
            "Non-Mandatory_a":    ("calibration", 14, 31, 32),
            "Non-Mandatory_b":    ("calibration", 14, 34, 35)
        }

        copy_dst = {
            "Mandatory_a":        [("OnePerson",  7, 33, 34)],
            "Mandatory_b":        [("OnePerson",  7, 36, 37)],
            "Non-Mandatory_a":    [("OnePerson", 8, 33, 34)],
            "Non-Mandatory_b":    [("OnePerson", 8, 36, 37)]
        }


    elif submodel == "JointTourFrequency":
        calib_workbook = CALIB_DIR / "06 Joint Tour Frequency" / f"06_JointTourFrequency_2023_{version}.xlsx"
        uec_src_workbook = UEC_DIR / "TM1.6.1 version" / "JointTours_TM1.6.1.xls"

        copy_src = {
             "Frequency":        ("calibration", 3, 22, 32, 32)
        }

        copy_dst = {
             "Frequency":        [("31_Frequency", 8, 27, 51, 51)],
        }

    elif submodel == "INMF":
        calib_workbook = CALIB_DIR / "07 Individual Non-Mandatory Tour Frequency" / f"07_IndividualNonMandatoryTourFreq_2023_{version}.xlsx"
        uec_src_workbook = UEC_DIR / "TM1.6.1 version" / "IndividualNonMandatoryTourFrequency_TM1.6.1.xls"

        copy_src = {
            "Full Time Worker":        ("calibration", 3, 79, 85),
            "Part Time Worker":    ("calibration", 4, 79, 85),
            #"University":             ("calibration", 5, 79, 85),
            "Non Worker":   ("calibration", 6, 79, 85),
            "Retired":    ("calibration", 7, 79, 85),
            # "Student of driving age":    ("calibration", 8, 69, 75),
            # "Student of non driving age":    ("calibration", 9, 69, 75),
            # "Child":    ("calibration", 10, 69, 75),
        }

        copy_dst = {
            "Full Time Worker":        [("1_FullTimeWorker", 7, 244, 250)],
            "Part Time Worker":    [("2_PartTimeWorker", 7, 244, 250)],
            #"University":             [("3_UnivStudent", 7, 244, 250)],
            "Non Worker":   [("4_NonWorker", 7, 244, 250)],
            "Retired":    [("5_Retiree", 7, 244, 250)],
            # "Student of driving age":    [("6_DrivingSchoolChild", 7, 244, 250)],
            # "Student of non driving age":    [("7_PreDrivingSchoolChild", 7, 244, 250)],
            # "Child":    [("8_PreSchoolChild", 7, 244, 250)],
        }

    elif submodel == "TourModeChoice":
        calib_workbook = CALIB_DIR / "11 Tour Mode Choice" / f"11_TourModeChoice_2023_{version}.xlsx"
        uec_src_workbook = UEC_DIR / "TM1.6.1 version" / "ModeChoice_TM1.6.1.xls"
        
        # sheet, column, startRow, endRow
        copy_src = {
            "work":          ("constants",  4,  3, 64),
            ## Leaving university and school as is
            # "university":    ("constants",  8,  3, 64),
            # "school":        ("constants", 12,  3, 64),
            "escort":        ("constants", 16,  3, 64),
            "shopping":      ("constants", 20,  3, 64),
            "eatout":        ("constants", 24,  3, 64),
            "othmaint":      ("constants", 28,  3, 64),
            "social":        ("constants", 32,  3, 64),
            "othdiscr":      ("constants", 36,  3, 64),
            "workbased":     ("constants", 40,  3, 64),
            
            "cbd_work":      ("CBD_SF",     9,  3, 10),
            "cbd_university":("CBD_SF",     9, 11, 18),
            "cbd_school":    ("CBD_SF",     9, 19, 26),
            "cbd_escort":    ("CBD_SF",     9, 27, 34),
            "cbd_shopping":  ("CBD_SF",     9, 27, 34),
            "cbd_eatout":    ("CBD_SF",     9, 35, 42),
            "cbd_othmaint":  ("CBD_SF",     9, 27, 34),
            "cbd_social":    ("CBD_SF",     9, 35, 42),
            "cbd_othdiscr":  ("CBD_SF",     9, 35, 42),
            "cbd_workbased": ("CBD_SF",     9, 43, 50)
        }
        
        copy_dst = {
            "work":          [("Work",       5, 414, 475)],
            ## Leaving university and school UEC as is
            # "university":    [("University", 5, 414, 475)],
            # "school":        [("School",     5, 414, 475)],
            "escort":        [("Escort",     5, 414, 475)],
            "shopping":      [("Shopping",   5, 414, 475)],
            "eatout":        [("EatOut",     5, 414, 475)],
            "othmaint":      [("OthMaint",   5, 414, 475)],
            "social":        [("Social",     5, 414, 475)],
            "othdiscr":      [("OthDiscr",   5, 414, 475)],
            "workbased":     [("WorkBased",  5, 417, 478)],
            
            "cbd_work":      [("Work",       5, 476, 483)],
            "cbd_university":[("University", 5, 476, 483)],
            "cbd_school":    [("School",     5, 476, 483)],
            "cbd_escort":    [("Escort",     5, 476, 483)],
            "cbd_shopping":  [("Shopping",   5, 476, 483)],
            "cbd_eatout":    [("EatOut",     5, 476, 483)],
            "cbd_othmaint":  [("OthMaint",   5, 476, 483)],
            "cbd_social":    [("Social",     5, 476, 483)],
            "cbd_othdiscr":  [("OthDiscr",   5, 476, 483)],
            "cbd_workbased": [("WorkBased",  5, 479, 486)]
        }

    elif submodel == "StopFrequency":
        calib_workbook = CALIB_DIR / "12 Stop Frequency" / f"12_StopFrequency_2023_{version}.xlsx"
        uec_src_workbook = UEC_DIR / "TM1.6.1 version" / "StopFrequency_TM1.6.1.xls"

        # sheet, startColumn, endColumn, startRow, endRow

        copy_src = {
            "work": ("constants", 19, 34, 6, 8),
            "escort": ("constants", 19, 34, 15, 17),
            "shop":("constants", 19, 34, 18, 20),
            "maintenance": ("constants", 19, 34, 21, 23),
            "eatout": ("constants", 19, 34, 24, 26),
            "visit": ("constants", 19, 34, 27, 29),
            "discretionary": ("constants", 19, 34, 30, 32),
            "atwork": ("constants", 19, 34, 33, 35),
            "joint": ("constants", 19, 34, 36, 38),
        }

        copy_dst = {
            "work": [("Work", 7, 22, 57, 59)],
            "escort": [("escort", 7, 22, 57, 59)],
            "shop": [("shop", 7, 22, 60, 62)],
            "eatout": [("eat", 7, 22, 64, 66)],
            "maintenance": [("maint", 7, 22, 60, 62)],
            "visit": [("visit", 7, 22, 64, 66)],
            "discretionary": [("discr", 7, 22, 59, 61)],
            "atwork": [("subtour", 7, 22, 19, 21)],
            "joint": [
                ("escort", 7, 22, 60, 62),
                ("shop", 7, 22, 63, 65),
                ("eat", 7, 22, 67, 69),
                ("maint", 7, 22, 63, 65),
                ("visit", 7, 22, 67, 69),
                ("discr", 7, 22, 62, 64)
            ]
        }
        
    elif submodel == "TripModeChoice":
        calib_workbook = CALIB_DIR / "15 Trip Mode Choice" / f"15_TripModeChoice_2023_{version}.xlsx"
        uec_src_workbook = UEC_DIR / "TM1.6.1 version" / "TripModeChoice_TM1.6.1.xls"
        
        # sheet, column, startRow, endRow
        copy_src = {
            "work":       ("constants",  7,  3, 39),
            # "university": ("constants", 15,  3, 39),
            # "school":     ("constants", 23,  3, 39),
            "escort":     ("constants", 31,  3, 39),  # indiv maint, indiv
            "shopping":   ("constants", 31,  3, 68),  # indiv maint, joint
            "eatout":     ("constants", 39,  3, 68),  # indiv disc, joint
            "othmaint":   ("constants", 31,  3, 68),  # indiv maint, joint
            "social":     ("constants", 39,  3, 68),  # indiv disc, joint
            "othdiscr":   ("constants", 39,  3, 68),  # indiv disc
            "workbased":  ("constants", 47,  3, 39)   # at work
        }
        
        copy_dst = {
            "work":       [("Work",       5, 514, 550)],
            # "university": [("University", 5, 517, 553)],
            # "school":     [("School",     5, 517, 553)],
            "escort":     [("Escort",     5, 517, 553)],
            "shopping":   [("Shopping",   5, 517, 582)],
            "eatout":     [("EatOut",     5, 517, 582)],
            "othmaint":   [("OthMaint",   5, 517, 582)],
            "social":     [("Social",     5, 517, 582)],
            "othdiscr":   [("OthDiscr",   5, 517, 582)],
            "workbased":  [("WorkBased",  5, 516, 552)]
        }
        
    else:
        raise ValueError(f"Don't understand SUBMODEL [{submodel}]")
    
    config = [(calib_workbook, copy_src, copy_dst)]

    return uec_src_workbook, config

def read_block_data(worksheet, start_column, end_column, start_row, end_row):
    """Read data from a block in a Calibration Worksheet"""
    data = []
    for col in range(start_column, end_column + 1):
        for row in range(start_row, end_row + 1):
            value = worksheet.cell(row=row, column=col).value
            if value is None:
                raise ValueError(f"Missing value at row {row}, column {col}")
            data.append(value)

    return data

def read_column_data(worksheet, column, start_row, end_row):
    """Read data from a specific column range in a Calibration Worksheet."""
    data = []
    for row in range(start_row, end_row + 1):
        cell_value = worksheet.cell(row=row, column=column).value
        if cell_value is None:
            raise ValueError(f"Data contains None/NA at row {row}; Cell Value: {cell_value}")
        data.append(cell_value)
    return data

def write_block_data(worksheet, data, start_column, end_column, start_row, end_row):
    """Write block data to a specific range starting at the start_column and start_row in UEC Workbook"""
    ## xlwt used 0-based index so adjust 1-based index to 0 
    if start_column > end_column or start_row > end_row:
        raise ValueError("Invalid destination block bounds")

    index = 0
    for col in range(start_column, end_column + 1):
        for row in range(start_row, end_row + 1):
            worksheet.write(row - 1, col - 1, data[index])
            index += 1


def write_column_data(worksheet, data, column, start_row):
    """Write data to a specific column starting at start_row in UEC Workbook."""
    for i, value in enumerate(data):
        # xlwt uses 0-based (row, col) indexes.
        worksheet.write(start_row + i - 1, column - 1, value)


def main():
    """Main function to update UEC files."""
    submodel, version = parse_arguments()
    
    print(f"SUBMODEL = {submodel}")
    print(f"ITERATION  = {version}")
    
    # Get configuration
    uec_src_workbook, config = get_config(submodel, version)
    
    print(f"UEC_SRC_WORKBOOK = {uec_src_workbook}")
    
    # Determine destination workbook name
    uec_dst_workbook = Path(str(uec_src_workbook)
                            .replace("TM1.0 version\\", "")
                            .replace("TM1.5.1 version\\", "")
                            .replace("TM1.6.1 version\\", "")
                            .replace("_TM1.6.1", "")
                            .replace("_TM1.5.1", "")
                            .replace("_TM1", ""))

    
    print(f"UEC_DST_WORKBOOK = {uec_dst_workbook}")
    
    # Load xls workbook (read) then create a writable copy.
    uec_read_workbook = open_workbook(uec_src_workbook, formatting_info=True)
    uec_workbook = xl_copy(uec_read_workbook)
    sheet_index_by_name = {
        name: idx for idx, name in enumerate(uec_read_workbook.sheet_names())
    }
    
    # Process each configuration set
    for calib_workbook, copy_src, copy_dst in config:
        print("-----------------------------------------------")
        print(f"CALIB_WORKBOOK   = {calib_workbook}")
        
        # Load calibration workbook
        calib_workbook_obj = load_workbook(calib_workbook, data_only=True)
        
        # Process each copy operation
        for name in copy_src.keys():
            if len(copy_src[name]) == 5:
                sheet, c1, c2, r1, r2 = copy_src[name]
                data = read_block_data(calib_workbook_obj[sheet], c1, c2, r1, r2)

                for dst_sheet, dc1, dc2, dr1, dr2 in copy_dst[name]:
                    if (c2 - c1, r2 - r1) != (dc2 - dc1, dr2 - dr1):
                        raise ValueError(f"Block dimensions differ for {name}")

                    print(f"Copying to {dst_sheet} @ "
                            f"({dr1},{dc1}) - ({dr2},{dc2})")
                    write_sheet = uec_workbook.get_sheet(sheet_index_by_name[dst_sheet])
                    write_block_data(write_sheet, data, dc1, dc2, dr1, dr2)
                continue

            calib_sheetname, calib_column, calib_start_row, calib_end_row = copy_src[name]
            
            print(f"Reading {name} from sheet {calib_sheetname} @ "
                  f"({calib_start_row},{calib_column}) - ({calib_end_row},{calib_column})")
            
            # Read data from calibration workbook
            calib_sheet = calib_workbook_obj[calib_sheetname]
            data = read_column_data(calib_sheet, calib_column, calib_start_row, calib_end_row)
            print(data)
            
            # Write data to each destination in UEC workbook
            destinations = copy_dst[name]
            for copynum, (uec_sheetname, uec_column, uec_start_row, uec_end_row) in enumerate(destinations, 1):
                print(f"Copying set {copynum}")
                print(f"Copying to {uec_sheetname} @ "
                      f"({uec_start_row},{uec_column}) - ({uec_end_row},{uec_column})")
                
                read_sheet = uec_read_workbook.sheet_by_name(uec_sheetname)
                write_sheet = uec_workbook.get_sheet(sheet_index_by_name[uec_sheetname])
                # Get value after last cell (if any) to preserve it
                uec_suffix_row = uec_end_row + 1
                cell_after_last_val = read_sheet.cell_value(uec_suffix_row - 1, uec_column - 1)
                
                if cell_after_last_val in (None, ""):
                    print("Cell after last is null")
                else:
                    print(f"Cell after last: {cell_after_last_val}")
                
                # Write the data
                write_column_data(write_sheet, data, uec_column, uec_start_row)
                
                # Restore the cell after last if it had a value
                if cell_after_last_val not in (None, ""):
                    write_sheet.write(uec_suffix_row - 1, uec_column - 1, cell_after_last_val)
        
        # Copy calibration workbook to Box directory (without version suffix)
        calib_workbook_no_vers = calib_workbook.name.replace(f"_{version}.xlsx", ".xlsx")
        box_dest = BOX_DIR / calib_workbook_no_vers
        print(f"Copying {calib_workbook} to {box_dest}")
        shutil.copy2(calib_workbook, box_dest)
    
    # Save the updated UEC workbook
    uec_workbook.save(uec_dst_workbook)
    print(f"Wrote {uec_dst_workbook}")


if __name__ == "__main__":
    main()
