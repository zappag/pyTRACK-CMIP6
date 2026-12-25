import os
from cdo import *
from netCDF4 import Dataset
import cfgrib
from pathlib import Path
from math import ceil
import subprocess
import random
import xarray as xr
import numpy as np

cdo = Cdo()

__all__ = ['cmip6_indat', 'regrid_cmip6', 'setup_files', 'calc_vorticity',
           'track_mslp', 'track_uv_vor850', 'setup_tr2nc',
           'tr2nc_mslp', 'tr2nc_vor','stats','steps_to_dates',
           'add_mean_field', 'subsample_timesteps', 'radial_maps','radial_maps_2',
           'filt_trtrs']

class cmip6_indat(object):
    """Class to obtain basic information about the CMIP6 input data."""
    def __init__(self, filename):
        """
        Reads the netCDF file and scans its variables.

        Parameters
        ----------


        filename : string
            Filename of a .nc file containing CMIP6 sea level pressure or wind
            velocity data.

        """
        self.filename = filename
        self.data = Dataset(filename, 'r')
        self.vars = [var for var in self.data.variables]

    def get_nx_ny(self):
        # returns number of latitudes and longitudes in the grid
        return str(len(self.data.variables['lon'][:])), \
                str(len(self.data.variables['lat'][:]))

    def get_grid_type(self):
        # returns the grid type
        return cdo.griddes(input=self.filename)[3]

    def get_variable_type(self):
        # returns the variable type
        return self.vars[-1]

    def get_timesteps(self):
        # returns the number of timesteps
        return int(len(self.data.variables['time'][:]))

class data_indat(object):
    """Class to obtain basic information about the CMIP6/ERA input data."""
    def __init__(self, filename, data_type='cmip6'):
        """
        Reads the netCDF file and scans its variables.

        Parameters
        ----------f


        filename : string
            Filename of a .nc file containing CMIP6 sea level pressure or wind
            velocity data.

        """
        self.filename = filename
        self.data_type = data_type
        self.data = Dataset(filename, 'r')
        self.vars = [var for var in self.data.variables]

    def get_nx_ny(self):
        # returns number of latitudes and longitudes in the grid
        if 'longitude' in self.data.variables and 'latitude' in self.data.variables:
            return str(len(self.data.variables['longitude'][:])), \
                   str(len(self.data.variables['latitude'][:]))
        elif 'lon' in self.data.variables and 'lat' in self.data.variables:
            return str(len(self.data.variables['lon'][:])), \
                   str(len(self.data.variables['lat'][:]))
        else:
            raise ValueError("Longitude and latitude variables not found in the data.")


    def get_grid_type(self):
        # returns the grid type
        return cdo.griddes(input=self.filename)[3]

    def get_variable_type(self):
        # returns the variable type
        return self.vars[-1]

    def get_timesteps(self):
        # returns the number of timesteps
        return int(len(self.data.variables['time'][:]))

    def has_equator(self):
        # check if the data has an equator
        if self.data_type == 'era5':
            if 0 in self.data.variables['latitude'][:]:
                return True
            else:
                return False
        elif self.data_type == 'cmip6':
            if 0 in self.data.variables['lat'][:]:
                return True
            else:
                return False

    def has_nh_pole(self):
        # check if the data has an NH
        if self.data_type == 'era5':
            if 90 in self.data.variables['latitude'][:]:
                return True
            else:
                return False
        elif self.data_type == 'cmip6':
            if 90 in self.data.variables['lat'][:]:
                return True
            else:
                return False

    def has_sh_pole(self):
        # check if the data has an NH
        if self.data_type == 'era5':
            if -90 in self.data.variables['latitude'][:]:
                return True
            else:
                return False
        elif self.data_type == 'cmip6':
            if -90 in self.data.variables['lat'][:]:
                return True
            else:
                return False

class track_indat(object):
    """Class to obtain basic information about a track file."""
    def __init__(self, filename):
        """
        Reads the track file file and scans its input

        Parameters
        ----------


        filename : string
            Filename of a track file containing 

        """
        self.filename = filename
        self.data = open(filename,'r')

    def get_n_added_vars(self):
        # returns number of added fields on the file
        for line in self.data:
            # reads value after ADD_FLD
            if 'ADD_FLD' in line:
                parts = line.split()
                add_fld_index = parts.index('ADD_FLD')
                if add_fld_index + 1 < len(parts):
                    value = parts[add_fld_index + 1]
                    return value
                else:
                    raise ValueError("No value found after ADD_FLD")

def setup_files():
    """
    Configure template input files according to local machine setup 
    and copy into TRACK directory for use during preprocessing and tracking.
    """
    # check if TRACK is installed
    if os.path.isdir(str(Path.home()) + "/track-master") == False:
        raise Exception("track-master is not installed.")    
    
    # edit RUNDATIN files
    for var in ['MSLP', 'MSLP_A', 'VOR', 'VOR_A']:
        with open('track_wrapper/indat/template.' + var + '.in', 'r') as file:
            contents = file.read()
        contents = contents.replace('DIR', str(Path.home()))
        with open('track_wrapper/indat/RUNDATIN.' + var + '.in', "w") as file:
            file.write(contents)

    # copy files into local TRACK directory
    os.system("cp track_wrapper/trackdir/* " + str(Path.home()) +
                "/track-master/") # calcvor and specfilt files
    os.system("cp track_wrapper/indat/RUNDATIN.* " + str(Path.home()) +
                "/track-master/indat") # RUNDATIN files
    os.system("cp track_wrapper/indat/calcvor_onelev.in " + str(Path.home()) +
                "/track-master/indat/.") # RUNDATIN files
    os.system("cp track_wrapper/data/* " + str(Path.home()) +
                "/track-master/data") # initial and adapt.dat0, zone.dat0
    os.system("cp track_wrapper/tr2nc_new.tar " + str(Path.home()) +
                "/track-master/utils") # for TR2NC setup
    return

def setup_tr2nc():
    """
    Set up and compile TR2NC for converting TRACK output to NetCDF.
    """
    # check if tr2nc_new.tar file exists
    if os.path.isfile(str(Path.home()) + "/track-master/utils/tr2nc_new.tar") == False:
        raise Exception("Please run the track_wrapper.setup_files function first.")

    os.system("cp track_wrapper/tr2nc_mslp.meta.elinor " + str(Path.home()) +
                "/track-master/utils")

    cwd = os.getcwd()
    os.chdir(str(Path.home()) + "/track-master/utils")
    os.system("mv TR2NC OLD_TR2NC")
    os.system("tar xvf tr2nc_new.tar")
    os.system("mv tr2nc_mslp.meta.elinor TR2NC/tr2nc_mslp.meta.elinor")

    os.environ["CC"] = "gcc"
    os.environ["FC"] = "gfortran"

    os.chdir(str(Path.home()) + "/track-master")
    os.system("make utils")

    os.chdir(cwd)
    return

def steps_to_dates(tr_fname, filename, hourshift=0, ERA5=False, track_mins=False):
    
    # read the the first date and time in the .nc file
    sdate = subprocess.check_output(f"cdo showdate {filename} | head -n 1 | awk '{{print $1}}'", shell=True)
    sdate = sdate.decode('utf-8').strip()
    
    # first hour
    stime1 = subprocess.check_output(f"cdo showtime {filename} | head -n 1 | awk '{{print $1}}'", shell=True)
    stime1 = stime1.decode('utf-8').strip()

    # second hour
    stime2 = subprocess.check_output(f"cdo showtime {filename} | head -n 1 | awk '{{print $2}}'", shell=True)
    stime2 = stime2.decode('utf-8').strip()

    # convert initial date to string for util/count, in format YYYYMMDDHH
    timestring=sdate[0:4]+sdate[5:7]+sdate[8:10]+stime1[0:2]

    # shift timestring by amount indicated in hourshift
    timestring=timestring_shift(timestring,hourshift)
    print(f"STEPS2DATES: Time string of initial step is: {timestring}")

    # determine increment in hours
    #if ERA5:
    print(stime1,stime2,timestring)
    timedelta=int(stime2[0:2])-int(stime1[0:2])
    if timedelta==0: # FIX THIS IS AN ASSUMPTION! ... SHOULD BE FIXED IN THE FUTURE
        timedelta=24
   
    print(f"STEPS2DATES: Time incrment is {timedelta}h")

    # make subidrectories with dates
    track_output_dir=os.path.dirname(tr_fname)
    track_output_name=os.path.basename(tr_fname)
    os.system(f"mkdir -p {track_output_dir}/dates")

    # count command: [filname] [Lat.] [Lng.] [Rad.] [Genesis (0)/Lysis (1)/Passing(2)/Passing Time(3)/All Times(4)] [Negate (1)] [Start Time, YYYYMMDDHH] [tstep]
    if not os.path.exists(f"{tr_fname}") and os.path.exists(f"{tr_fname}.gz"):
        os.system("gzip -d " + tr_fname + ".gz")
    elif not os.path.exists(f"{tr_fname}") and not os.path.exists(f"{tr_fname}.gz"):
        raise Exception("missing track file for date conversione")

    count=str(Path.home()) + "/track-master/utils/bin/count " + tr_fname + " 0 0 5 4 0 "  + timestring + " " + str(timedelta)
    os.system(f"{count} ")

    # move files to dates subdirectories
    os.system(f"mv {tr_fname}.new {track_output_dir}/dates/{track_output_name}")


    # if track_mins:
    #     print("converting mins (neg files) to dates")
    #     # count command: [filname] [Lat.] [Lng.] [Rad.] [Genesis (0)/Lysis (1)/Passing(2)/Passing Time(3)/All Times(4)] [Negate (1)] [Start Time, YYYYMMDDHH] [tstep]
    #     tr_fname=f"{track_output_dir}/tr_trs_neg"
    #     os.system("gzip -d " + tr_fname + ".gz")
    #     count=str(Path.home()) + "/track-master/utils/bin/count " + tr_fname + " 0 0 5 4 0 "  + timestring + " " + str(timedelta)
    #     os.system(f"{count} ")

    #     ff_fname=f"{track_output_dir}/ff_trs_neg"
    #     os.system("gzip -d " + ff_fname + ".gz")
    #     count=str(Path.home()) + "/track-master/utils/bin/count " + ff_fname + " 0 0 5 4 0 "  + timestring + " " + str(timedelta)
    #     os.system(f"{count} ")

    #     # move files to dates subdirectories
    #     os.system(f"mv {tr_fname}.new {track_output_dir}/dates/tr_trs_neg")
    #     os.system(f"mv {ff_fname}.new {track_output_dir}/dates/ff_trs_neg")
    # else:
    #     print("converting max (pos files) to dates")
    #     # count command: [filname] [Lat.] [Lng.] [Rad.] [Genesis (0)/Lysis (1)/Passing(2)/Passing Time(3)/All Times(4)] [Negate (1)] [Start Time, YYYYMMDDHH] [tstep]
    #     tr_fname=f"{track_output_dir}/tr_trs_pos"
    #     os.system("gzip -d " + tr_fname + ".gz")
    #     count=str(Path.home()) + "/track-master/utils/bin/count " + tr_fname + " 0 0 5 4 0 "  + timestring + " " + str(timedelta)
    #     os.system(f"{count} ")

    #     ff_fname=f"{track_output_dir}/ff_trs_pos"
    #     os.system("gzip -d " + ff_fname + ".gz")
    #     count=str(Path.home()) + "/track-master/utils/bin/count " + ff_fname + " 0 0 5 4 0 "  + timestring + " " + str(timedelta)
    #     os.system(f"{count} ")

    #     # move files to dates subdirectories
    #     os.system(f"mv {tr_fname}.new {track_output_dir}/dates/tr_trs_pos")
    #     os.system(f"mv {ff_fname}.new {track_output_dir}/dates/ff_trs_pos")

    return

def timestring_shift(tstring,hshift):
    import pandas as pd

    # tstring: YYYYMMDDHH
    # hshift: hours to shift the timestring by (integer)

    # Convert timestring to pandas Timestamp
    timestamp = pd.to_datetime(tstring, format='%Y%m%d%H')

    # Adjust the Timestamp by hshift
    adjusted_timestamp = timestamp + pd.Timedelta(hours=hshift)

    # Convert the adjusted Timestamp back to string in the format 'YYYYMMDDHH'
    adjusted_tstring = adjusted_timestamp.strftime('%Y%m%d%H')

    return adjusted_tstring

# =======================
# PREPROCESSING FUNCTIONS
# =======================
#

def merge_uv_CMIP6(file1, file2, outfile):
    """
    Merge CMIP6 U and V files into a UV file.

    Parameters
    ----------

    file1 : string
        Path to .nc file containing either U or V data

    file2 : string
        Path to .nc file containing either V or U data, opposite of file1

    outfile : string
        Path of desired output file

    """
    data1 = cmip6_indat(file1)
    data2 = cmip6_indat(file2)

    if data1.get_variable_type() == 'ua':
        u_file = file1
        v_file = file2

    elif data1.get_variable_type() == 'va':
        u_file = file2
        v_file = file1

    else:
        raise Exception("Invalid input variable type. Please input CMIP6 \
                            ua or va file.")

    cdo.merge(input=" ".join((u_file, v_file)), output=outfile)
    print("Merged U and V files into UV file.")
    return

def merge_uv_ERA5(file1, file2, outfile):
    """
    Merge CMIP6 U and V files into a UV file.

    Parameters
    ----------

    file1 : string
        Path to .nc file containing either U or V data

    file2 : string
        Path to .nc file containing either V or U data, opposite of file1

    outfile : string
        Path of desired output file


    """
    data1 = cmip6_indat(file1)
    data2 = cmip6_indat(file2)

    if data1.get_variable_type() == 'u':
        u_file = file1
        v_file = file2

    elif data1.get_variable_type() == 'v':
        u_file = file2
        v_file = file1

    else:
        raise Exception("Invalid input variable type. Please input ERA5 \
                            u or v file.")

    # Create temporary directory one folder back
    temp_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(file1))), "temp_uv")
    print("Temporary directory for merged U and V files: ", temp_dir)

    if not os.path.exists(temp_dir):
        os.makedirs(temp_dir)

    # Set the output file path in the temporary directory
    outfile = os.path.join(temp_dir, os.path.basename(outfile))

    # Check if the merged file already exists
    if os.path.isfile(outfile):
        print("Merged U and V file already exists, found file: ", outfile)
        
    elif os.path.isfile(outfile[:-3] + "_filled.nc"):
        print("Merged U and V file already exists, found file: ", outfile[:-3] + "_filled.nc")
        outfile = outfile[:-3] + "_filled.nc"
        
    else:
        print("Merging u&v files")
        cdo.merge(input=" ".join((u_file, v_file)), output=outfile)
        print("Merged U and V files into UV file named: ", outfile)
        
    return outfile, temp_dir

def merge_uv(file1, file2, outfile,uname,vname):
    """
    Merge  U and V files into a UV file.

    Parameters
    ----------

    file1 : string
        Path to .nc file containing either U or V data

    file2 : string
        Path to .nc file containing either V or U data, opposite of file1

    outfile : string
        Path of desired output file


    """
    data1 = cmip6_indat(file1)
    data2 = cmip6_indat(file2)

    if data1.get_variable_type() == uname:
        u_file = file1
        v_file = file2

    elif data1.get_variable_type() == vname:
        u_file = file2
        v_file = file1

    else:
        raise Exception("Invalid input variable type. Please input ERA5 \
                            u or v file.")

    # Create temporary directory one folder back
    #temp_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(file1))), "temp_uv")
    temp_dir = os.path.join(os.path.dirname(os.path.dirname(file1)), "temp_uv")
    print("Temporary directory for merged U and V files: ", temp_dir)

    if not os.path.exists(temp_dir):
        os.makedirs(temp_dir)

    # Set the output file path in the temporary directory
    outfile = os.path.join(temp_dir, os.path.basename(outfile))

    # Check if the merged file already exists
    if os.path.isfile(outfile):
        print("Merged U and V file already exists, found file: ", outfile)
        
    elif os.path.isfile(outfile[:-3] + "_filled.nc"):
        print("Merged U and V file already exists, found file: ", outfile[:-3] + "_filled.nc")
        outfile = outfile[:-3] + "_filled.nc"
        
    else:
        print("Merging u&v files")
        cdo.merge(input=" ".join((u_file, v_file)), output=outfile)
        print("Merged U and V files into UV file named: ", outfile)
        
    return outfile, temp_dir

def regrid_cmip6(input, outfile):
    """
    Detect grid of input CMIP6 data and regrid to gaussian grid if necessary.

    Parameters
    ----------

    input : string
        Path to .nc file containing input data

    outfile : string
        Desired path of regridded file

    """
    data = cmip6_indat(input)

    gridtype = data.get_grid_type()

    # check if regridding is needed, do nothing if already gaussian
    if gridtype == 'gridtype  = gaussian':
        print("No regridding needed.")

    # check for resolution and regrid
    else:
        nx, ny = data.get_nx_ny()
        if int(ny) <= 80:
            cdo.remapcon("n32", input=input, output=outfile)
            grid = 'n32'
        elif int(ny) <= 112:
            cdo.remapcon("n48", input=input, output=outfile)
            grid = 'n48'
        elif int(ny) <= 150:
            cdo.remapcon("n64", input=input, output=outfile)
            grid = 'n64'
        else:
            cdo.remapcon("n80", input=input, output=outfile)
            grid = 'n80'
        print("Regridded to " + grid + " Gaussian grid.")

    return

def calc_vorticity(uv_file, outfile, copy_file=True, cmip6=True):
    """
    Use TRACK to calculate vorticity at 850 hPa from horizontal wind velocities.

    Parameters
    ----------

    uv_file : string
        Path to .nc file containing combined U and V data

    outfile : string
        Desired base name of .dat vorticity file that will be output into the
        track-master/indat directory.

    ext: extension to avoid overwriting files

    copy_file : boolean, optional
        Whether or not the uv_file will be copied into the TRACK directory. This
        is not needed within the tracking functions, but needed for manual use.

    cmip6 : boolean, optional
        Whether or not input file is from CMIP6.

    """
    cwd = os.getcwd()

    # check if outfile is base name
    if (os.path.basename(outfile) != outfile) or (outfile[-4:] != '.dat'):
        raise Exception("Please input .dat file basename only. The output file " +
                            "will be found in the track-master/indat directory.")

    # gather information about data
    year = cdo.showyear(input=uv_file)[0]

    if cmip6 == True:
        uv = cmip6_indat(uv_file)
        nx, ny = uv.get_nx_ny()
        u_name = uv.vars[-2]
        v_name = uv.vars[-1]

    else:
        uv = Dataset(uv_file, 'r')
        vars = [var for var in uv.variables]
        nx = str(len(uv.variables['longitude'][:]))
        ny = str(len(uv.variables['latitude'][:]))
        u_name = vars[-2]
        v_name = vars[-1]
    

    #tempname = "temp_file.nc"
    tempname = os.path.basename(uv_file)

    # removing .dat to create extension
    ext=outfile[7:-4]
    print(ext)


    # if copy_file == True: # copy input data to TRACK/indat directory

    #     os.system("cp " + uv_file + " " + str(Path.home()) + 
    #                 "/track-master/indat/" + tempname)
    # else: # if uv_file is already in the track-master/indat directory

    #     os.system("ln -fs " + uv_file + " " + str(Path.home()) + "/track-master/indat/" + tempname)
        
    os.chdir(str(Path.home()) + "/track-master") # change to track-master directory

    # generate input file and calculate vorticity using TRACK
    os.system("sed -e \"s/VAR1/"+ u_name + "/;s/VAR2/" + v_name + "/;s/NX/" +
                nx + "/;s/NY/" + ny + "/;s/LEV/85000/;s/VOR/" + outfile +
                "/\" indat/calcvor_onelev.in > indat/calcvor_onelev_" + ext + ".in")
    os.system("bin/track.linux -i " + tempname + " -f " + ext + " < indat/calcvor_onelev_" + ext + ".in")
    os.chdir(cwd) # change back to working directory

    return

#
# =============
# RUNNING TRACK
# =============
#

def track_mslp(input, outdirectory, NH=True, ysplit=False, cmip6=True, keepSpectralFiltered=False):
    """
    Run TRACK on CMIP6 sea level pressure data.

    Parameters
    ----------

    input : string
        Path to .nc file containing CMIP6 psl data

    outdirectory : string
        Path of directory to output tracks to

    NH : boolean, optional
        If true, tracks the Northern Hemisphere. If false, tracks Southern
        Hemisphere.

    ysplit : boolean, default is false
        If true, splits the years into separate files for tracking.

    """

    # set relevant file paths
    outdir = os.path.abspath(os.path.expanduser(outdirectory))
    input_basename = os.path.basename(input)

    # read data charactheristics
    if cmip6:
        data = data_indat(input,'cmip6')
        if ("psl" not in data.vars):
            raise Exception("Invalid input variable type.")
    else:
        data = data_indat(input,'era5')
        if ("msl" not in data.vars):
            raise Exception("Invalid input variable type.")
    nx, ny = data.get_nx_ny()


    print("Starting preprocessing.")
    # remove unnecessary variables
    print("Remove unnecessary variables.")
    input_e = input[:-3] + "_extr.nc"

    # remove input_e if exists
    if os.path.isfile(input_e):
        os.system("rm " + input_e)

    if "time_bnds" in data.vars:
        ncks = "time_bnds"
        if "lat_bnds" in data.vars:
            ncks += ",lat_bnds,lon_bnds"
        os.system("ncks -C -O -x -v " + ncks + " " + input + " " + input_e)
    elif "lat_bnds" in data.vars:
        os.system("ncks -C -O -x -v lat_bnds,lon_bnds " + input + " " + input_e)
    else:
        input_e = input

    # interpolate, if not gaussian
    gridtype = data.get_grid_type()
    if gridtype == 'gridtype  = gaussian':
        print("No regridding needed.")
        input_eg = input_e
    else:
    # regrid
        input_eg = input_e[:-3] + "_gaussian.nc"
        regrid_cmip6(input_e, input_eg)

    # fill missing values
    input_egf = input_eg[:-3] + "_filled.nc"
    if os.path.isfile(input_egf):
        print("File without fillValue and missing_value already exists.")
    else:
        os.system("ncatted -a _FillValue,,d,, -a missing_value,,d,, " + input_eg +
              " " + input_egf)
        print("Filled/missing attributes removed") 

    # clean up 
    if os.path.isfile(input_e):
        os.system("rm " + input_e)

    if os.path.isfile(input_eg):
        os.system("rm " + input_eg)

    # Link data to TRACK directory
    print('Linking data to TRACK/indat')
    filled=input_egf
    os.system("ln -fs '" + filled + "' " + str(Path.home()) + "/track-master/indat/" + input_basename)

    # change working directory
    cwd = os.getcwd()
    os.chdir(str(Path.home()) + "/track-master")

    # Years
    years = cdo.showyear(input=filled)[0].split()
    print("Years: ", years)

    if not ysplit:
        years = [years[-1]]
    
    if NH == True:
        hemisphere = "NH"
    else:
        hemisphere = "SH"
    
    ext=str(random.randint(0, 100000))

    # do tracking for one year at a time
    for year in years:
        print("Running TRACK for year: " + year + "...")

        # select year from data
        if ysplit:
            print("Splitting: " + year)
            year_file = input_basename[:-3] + "_" + year + ".nc"
            cdo.selyear(year, input="indat/"+input_basename, output="indat/"+year_file)
        else:
            year_file=input_basename
        
        # directory containing year specific track output
        c_input = hemisphere + "_" + year + "_T63mslp"

        # get number of timesteps and number of chunks for tracking
        data = cmip6_indat("indat/"+year_file)
        ntime = data.get_timesteps()
        nchunks = ceil(ntime/62)

        # spectral filtering
        # NOTE: NORTHERN HEMISPHERE; add SH option???
        fname = "T63filt_" + ext +  ".dat"
        
        
        line_1 = "sed -e \"s/NX/" + nx + "/;s/NY/" + ny + \
                    "/;s/TRUNC/63/\" specfilt_nc.in > spec_T63_nx" + nx + "_ny" + ny + ".in"
        line_2 = "bin/track.linux -i " + year_file + " -f " + ext + \
                    " < spec_T63_nx" + nx + "_ny" + ny + ".in"
        line_3 = "mv outdat/specfil." + ext + "_band001 indat/" + fname
        line_4 = "rm outdat/specfil." + ext + "_band000 outdat/interp_th." + ext
        # NH
        line_5 = "master -c=" + c_input + " -e=track.linux -d=now -i=" + \
                    fname + " -f=" + ext + \
                    " -j=RUN_AT.in -k=initial.T63_" + hemisphere + \
                    " -n=1,62," + str(nchunks) + " -o='" + outdir + \
                    "' -r=RUN_AT_ -s=RUNDATIN.MSLP"

       
        

        # setting environment variables
        os.environ["CC"] = "gcc"
        os.environ["FC"] = "gfortran"
        os.environ["ARFLAGS"] = ""
        os.environ["PATH"] += ":." 

        # executing the lines to run TRACK
        print("Spectral filtering...")
        os.system(line_1)
        os.system(line_2)
        print(year_file)
        os.system(line_3)

        print("Running TRACK...")
        os.system(line_5)

        print("Converting steps to dates")
        
        # set track mins to True to convert only the minimum of mslp
        print(outdir + "/" + c_input + "/ff_trs_neg")
        steps_to_dates(outdir + "/" + c_input + "/ff_trs_neg", "indat/"+year_file)
        steps_to_dates(outdir + "/" + c_input + "/tr_trs_neg", "indat/"+year_file)

        # move .nc output to outdir
        os.system("mv outdat/ff_trs." + ext + ".nc " + outdir + "/" + c_input + "/ff_trs_neg.nc")
        os.system("mv outdat/tr_trs." + ext + ".nc " + outdir + "/" + c_input + "/tr_trs_neg.nc")
        
        # cleanup
        os.system(line_4)    
        os.system("rm indat/"+year_file)
        if keepSpectralFiltered:
            input_s=input[:-3] + "_specfilt.nc"
            os.system("converters/bin2nc indat/" + fname + " " + input_s)
        else:
            os.system("rm indat/"+fname)
            
    os.chdir(cwd)

    return



def track_uv_vor850(infile, outdirectory, infile2='none', NH=True, ysplit=False, cmip6=True):
    """
    Calculate 850 hPa vorticity from CMIP6 horizontal wind velocity data
    and run TRACK.

    Parameters
    ----------

    infile : string
        Path to .nc file containing combined CMIP6 UV data

    outdirectory : string
        Path of directory to output tracks to

    infile2 : string, optional
        Path to second input file, if U and V are in separate files and
        need to be combined.

    NH : boolean, optional
        If true, tracks the Northern Hemisphere. If false, tracks Southern
        Hemisphere.

    netcdf : boolean, optional
        If true, converts TRACK output to netCDF format using TR2NC utility.

    cmip6: boolean, optional
        if True, input files are from CMIP6. If False, input files are from ERA5.
    """
    
    # convert to full path the output track directory
    outdir = os.path.abspath(os.path.expanduser(outdirectory))
    
    # check if U and V are in the same file, if not merge them in "input"
    if infile2 == 'none':
        input = infile

    else: # if U and V separate, merge into UV file
        outfile_uv = infile[:-3] + "_merged.nc"
        outfile_uv = outfile_uv.replace("_ua_", "_uv_").replace("_u_", "_uv_")
        if cmip6:
            outfile_uv, tempdir = merge_uv(infile, infile2, outfile_uv,'ua','va')
        else:
            outfile_uv, tempdir = merge_uv(infile, infile2, outfile_uv,'u','v')
        input = os.path.join(tempdir, os.path.basename(outfile_uv))
    
    print("input file for wind is: ", input)
    input_basename = os.path.basename(input)

    # read data charactheristics
    if cmip6:
        data = data_indat(input,'cmip6')
        if ("va" not in data.vars) or ("ua" not in data.vars):
            raise Exception("Invalid input variable type. Please input either " +
                                "a combined uv file or both ua and va from CMIP6.")
    else:
        data = data_indat(input,'era5')
        if ("v" not in data.vars) or ("u" not in data.vars):
            raise Exception("Invalid input variable type. Please input either " +
                                "a combined uv file or both ua and va from CMIP6.")
    nx, ny = data.get_nx_ny()


    print("Starting preprocessing.")
    # remove unnecessary variables
    print("Remove unnecessary variables.")
    input_e = input[:-3] + "_extr.nc"

    if "time_bnds" in data.vars:
        ncks = "time_bnds"
        if "lat_bnds" in data.vars:
            ncks += ",lat_bnds,lon_bnds"
        os.system("ncks -C -O -x -v " + ncks + " " + input + " " + input_e)
    elif "lat_bnds" in data.vars:
        os.system("ncks -C -O -x -v lat_bnds,lon_bnds " + input + " " + input_e)
    else:
        input_e = input
  

    # interpolate, if not gaussian
    gridtype = data.get_grid_type()
    if gridtype == 'gridtype  = gaussian':
        print("No regridding needed.")
        input_eg = input_e
    else:
    # regrid
        input_eg = input_e[:-3] + "_gaussian.nc"
        regrid_cmip6(input_e, input_eg)

    # fill missing values
    input_egf = input_eg[:-3] + "_filled.nc"
    if os.path.isfile(input_egf):
        print("Filled file already exists.")
    else:
        os.system("ncatted -a _FillValue,,d,, -a missing_value,,d,, " + input_eg +
              " " + input_egf)
        print("Filled missing values, if any.")    

    # clean up 
    if input_e != input:
        os.system("rm " + input_e)

    if input_eg != input_e:
        os.system("rm " + input_eg)
    

    # Link data to TRACK directory
    print('Linking data to TRACK/indat')
    filled=input_egf
    os.system("ln -fs '" + filled + "' " + str(Path.home()) + "/track-master/indat/" + input_basename)

    # change working directory
    cwd = os.getcwd()
    os.chdir(str(Path.home()) + "/track-master")

    # Years
    years = cdo.showyear(input=filled)[0].split()
    print("Years: ", years)

    if not ysplit:
        years = [years[-1]]
    
    if NH == True:
        hemisphere = "NH"
    else:
        hemisphere = "SH"

    ext=str(random.randint(0, 100000))

    # do tracking for one year at a time
    for year in years:
        print("Running TRACK for year: " + year + "...")

        # select year from data
        if ysplit:
            print("Splitting: " + year)
            year_file = input_basename[:-3] + "_" + year + ".nc"
            cdo.selyear(year, input="indat/"+input_basename, output="indat/"+year_file)
        else:
            year_file=input_basename

        # directory containing year specific track output
        c_input = hemisphere + "_" + year + "_T42vor850"

        # get number of timesteps and number of chunks for tracking
        data = cmip6_indat("indat/"+year_file)
        ntime = data.get_timesteps()
        nchunks = ceil(ntime/62)

        # calculate vorticity from UV
        vor850_temp_name = "vor850_" + ext + ".dat"
        calc_vorticity("indat/"+year_file, vor850_temp_name, copy_file=False, cmip6=cmip6)

        fname = "T42filt_" + vor850_temp_name + ".dat"
        line_1 = "sed -e \"s/NX/" + nx + "/;s/NY/" + ny + \
            "/;s/TRUNC/42/\" specfilt.in > spec_T42_nx" + nx + "_ny" + ny + ".in"
        line_2 = "bin/track.linux -i " + vor850_temp_name + " -f " + ext + \
            " < spec_T42_nx" + nx + "_ny" + ny + ".in"
        line_3 = "mv outdat/specfil." + ext + "_band001 indat/" + fname
        line_4 = "rm outdat/specfil." + ext + "_band000 outdat/interp_th." + ext
        # NH
        line_5 = "master -c=" + c_input + " -e=track.linux -d=now -i=" + \
            fname + " -f=" + ext + \
            " -j=RUN_AT.in -k=initial.T42_" + hemisphere + \
            " -n=1,62," + \
            str(nchunks) + " -o='" + outdir + \
            "' -r=RUN_AT_ -s=RUNDATIN.VOR"

        # setting environment variables
        os.environ["CC"] = "gcc"
        os.environ["FC"] = "gfortran"
        os.environ["ARFLAGS"] = ""
        os.environ["PATH"] += ":." 

        # executing the lines to run TRACK
        print("Spectral filtering...")

        os.system(line_1)
        os.system(line_2)
        os.system(line_3)

        print("Running TRACK...")
        os.system(line_5)

        print("Converting steps to dates")
        steps_to_dates(outdir + "/" + c_input + "/ff_trs_pos", "indat/"+year_file)
        steps_to_dates(outdir + "/" + c_input + "/tr_trs_pos", "indat/"+year_file)

        # move .nc output to outdir
        os.system("mv outdat/ff_trs." + ext + ".nc " + outdir + "/" + c_input + "/ff_trs_pos.nc")
        os.system("mv outdat/tr_trs." + ext + ".nc " + outdir + "/" + c_input + "/tr_trs_pos.nc")

        # cleanup TRACK
        os.system("rm indat/"+year_file)
        os.system("rm indat/"+fname)
        os.system("rm indat/"+vor850_temp_name)
        os.system(line_4)
        #os.system("rm outdat/initial.vor850_" + ext)
        os.system("rm indat/calcvor_onelev_" + ext + ".in")
        
    # if input was merged, remove the merged and filled files
    if infile2 != 'none':
        os.system("rm " + input)
    os.system("rm " + filled)

    os.chdir(cwd)
    return


#
# ========================
# POSTPROCESSING FUNCTIONS
# ========================
#

def tr2nc_mslp(input):
    """
    Convert MSLP tracks from ASCII to NetCDF using TR2NC utility

    Parameters
    ----------

    input : string
        Path to ASCII file containing tracks

    """
    fullpath = os.path.abspath(input)
    cwd = os.getcwd()
    os.chdir(str(Path.home()) + "/track-master/utils/bin")
    os.system("tr2nc '" + fullpath + "' s ../TR2NC/tr2nc_mslp.meta.elinor")
    os.chdir(cwd)
    return

def tr2nc_vor(input):
    """
    Convert vorticity tracks from ASCII to NetCDF using TR2NC utility

    Parameters
    ----------

    input : string
        Path to ASCII file containing tracks

    """
    fullpath = os.path.abspath(input)
    cwd = os.getcwd()
    os.chdir(str(Path.home()) + "/track-master/utils/bin")
    os.system("tr2nc '" + fullpath + "' s ../TR2NC/tr2nc.meta.elinor")
    os.chdir(cwd)
    return

def find_directories_with_file(root_dir, file_name):
    matching_directories = []

    # Iterate over all subdirectories and files in the root directory
    for dirpath, dirnames, filenames in os.walk(root_dir):
        if file_name in filenames:
            matching_directories.append(dirpath)

    return matching_directories

# Specify the root directory where you want to start the search
root_directory = '/path/to/root_directory'

# Specify the file name you are looking for
file_to_find = 'example.txt'

# Find directories containing the file
result = find_directories_with_file(root_directory, file_to_find)


from pathlib import Path

def list_track_files(dirname, tracksname, sy=None, ly=None):
    """
    List available track files and perform a sanity check for missing years.

    Parameters:
    -----------
    dirname : str
        Path to the directory containing track files.
    tracksname : str
        Name of the track files to search for.
    sy : int, optional
        Starting year (inclusive). If None, the earliest year is used.
    ly : int, optional
        Last year (inclusive). If None, the latest year is used.

    Returns:
    --------
    tuple
        A tuple containing:
        - file_list (list): Sorted list of track file paths.
        - sy (int): Starting year.
        - ly (int): Last year.

    Raises:
    -------
    ValueError
        If there are missing years in the directory for the specified range.
    """
    years_set = set()  # This will store unique years
    file_list = []

    for path in Path(dirname).glob(f"*/{tracksname}"):
        # Extract years
        if "/" in tracksname: 
            # if track files are contained in a subdirectory
            year = path.parts[-3].split('_')[-2]
        else:
            # standard setup
            year = path.parts[-2].split('_')[-2]
        years_set.add(year)
        if sy is not None and int(year) < sy:
            continue
        if ly is not None and int(year) > ly:
            continue
        file_list.append(path)

    file_list.sort()
    ny = len(file_list)

    if sy is None:
        sy = int(min(years_set))
    if ly is None:
        ly = int(max(years_set))

    # Sanity check: Ensure all years are available
    if ly - sy + 1 != ny:
        raise ValueError("Missing years in directory for stats calculation")

    return file_list, sy, ly, ny

## GZ+
def stats(dirname,tracksname,statstype="std",sy=None,ly=None,ext=None):
    """
    dirname : string
        Path to directory of tracking analysis (not individual years)
    tracksname : string
        Name of files to be used for tracking, e.g. tr_trs_pos/tr_trs_neg/ff_trs_pos_TP5mean/..
    statstype : string referring to the type of stats to be calculated. 
                - std:  track density/genesys/lysys....
                - addX: produce mean intensity of added field #X.
    sy : int
        Starting year (optional, take all years until ly if not specified)
    ly : int
        Last year (optional, take all years from sy if not specified)
    """
    
    # NOTE CHANGE NOMENCLATURE OF OUTPUT FILE TO INTENSITY (FOLLOWED BY NAME ADD FIELD)

    trackmaster=(str(Path.home()) + "/track-master/")
    utils=(str(Path.home()) + "/track-master/utils/")
    indat=(str(Path.home()) + "/track-master/indat/")
    outdat=(str(Path.home()) + "/track-master/outdat/")
    stats=dirname + "/stats/"

    if not os.path.exists(stats):
        Path(stats).mkdir(parents=True, exist_ok=True)

    # set stat file type depending on options (test)
    if statstype == "std":
        stat_file=f"{Path.home()}/pyTRACK-CMIP6/track_wrapper/indat/STATS_standard_template.in"
    elif statstype[0:3] == "add":
        stat_file=f"{Path.home()}/pyTRACK-CMIP6/track_wrapper/indat/STATS_addfld_template.in"
        fldnum=statstype[3]
    stat_file_name=os.path.basename(stat_file)

    file_list,sy,ly,ny=list_track_files(dirname, tracksname, sy, ly)

    # # list available track files
    # years_set = set()  # This will store unique years
    # file_list = []
    # for path in Path(dirname).glob(f"*/{tracksname}"):
    #     # extract year
    #     year=path.parts[-2].split('_')[-2]
    #     years_set.add(year)
    #     if sy is not None and int(year) < sy:
    #         continue
    #     if ly is not None and int(year) > ly:
    #         continue        
    #     file_list.append(path)
    # file_list.sort()
    # ny=len(file_list)
    
    # if sy is  None:
    #     sy=int(min(years_set))
    # if ly is None:
    #     ly=int(max(years_set))
    
    # # sanity check all years are available
    # if ly-sy+1 != ny:
    #     print("Missing years in directory for stats calculation")
    #     return

    # define extension
    ext=f"{statstype}_{sy}-{ly}"

    # create combine file
    os.chdir(dirname)
    cfile="combine_" + str(sy) + "-" + str(ly) + ".in"
    if os.path.exists(cfile):
        os.remove(cfile)

    cfile_obj=open(cfile,'w')
    cfile_obj.write(str(ny) + "\n")
    cfile_obj.write('2\n')
    cfile_obj.write('3\n')
    for path in file_list:
        cfile_obj.write(str(path) + "\n")
    cfile_obj.close()

    # run combine utility
    os.chdir(stats)
    command=utils + "bin/combine < " + dirname + "/" + cfile
    os.system(command)
    tr_combined=stats+'/'+'combined_tr_trs'
    tr_combined1=f"{stats}/combined_{tracksname}_{sy}-{ly}"
    os.system(f"mv {tr_combined} {tr_combined1}")

    # update stats file replacing string
    stat_file1=stat_file_name.replace("template",f"{tracksname}_{sy}-{ly}")
    stat_out=f"{indat}/{stat_file1}"
    with open(stat_out,'w') as outfile:
        if statstype == "std":
            subprocess.run(["sed","s:tr_trs:"+tr_combined1+":", stat_file],stdout=outfile)
        elif statstype[0:3] == "add":
            subprocess.run(["sed","-e","s:tr_trs:"+tr_combined1+":","-e","s:fldnum:"+str(fldnum)+":", stat_file],stdout=outfile)

    
    # copy gridT63 file
    os.system(f"cp {Path.home()}/pyTRACK-CMIP6/track_wrapper/indat/gridT63.dat {indat}")

    # # update all_pr_in
    # allpr_out=stats+"all_pr_in"
    # with open(allpr_out,'w') as outfile:
    #     subprocess.run(["sed","s:STAT_FILE:"+str(stat_file1)+":", indat + "all_pr_in"],stdout=outfile)
    # os.system("chmod u+x " + stats + "all_pr_in")

    # run stats
    os.chdir(trackmaster)
    #os.system("bin/track.linux " + " -f " + ext + " < " + stat_out + " > output_stats_" + ext + ".log 2>&1")
    os.system("bin/track.linux " + " -f " + ext + " < " + stat_out + " 1>/dev/null 2>&1")


    # standard output files
    sstat="stat_trs." + ext
    sstat_nc="stat_trs." + ext + "_1.nc"
    sstat_scl="stat_trs_scl." + ext
    sstat_scl_nc="stat_trs_scl." + ext + "_1.nc"
    # renamed output files
    sstat1=sstat.replace("stat_trs",f"{tracksname}")
    sstat_nc1=sstat_nc.replace("stat_trs",f"{tracksname}")
    sstat_scl1=sstat_scl.replace("stat_trs",f"{tracksname}")
    sstat_scl_nc1=sstat_scl_nc.replace("stat_trs",f"{tracksname}")

    subprocess.run(["mv", outdat + sstat_nc , stats + sstat_nc1])
    subprocess.run(["mv", outdat + sstat_scl_nc , stats + sstat_scl_nc1])
    subprocess.run(["mv", dirname + "/" + cfile, stats + "/" + cfile])
    subprocess.run(["mv", stat_out, stats + "/" + stat_file1]) 


    subprocess.run(["rm", outdat + sstat])
    subprocess.run(["rm", outdat + sstat_scl])
    subprocess.run(["rm", outdat + "initial." + ext])
    subprocess.run(["rm", outdat + "init_trs." + ext])
    subprocess.run(["rm", outdat + "disp_trs." + ext])
    subprocess.run(["rm", outdat + "ff_trs." + ext])
    subprocess.run(["rm", outdat + "ff_trs." + ext + '.nc'])


def add_mean_field(infile, trackfile, radius, fieldname, scaling=1,hourshift=0, missing=False, cmip6=True,operation="mean",interpolation="spline",centering="default"):
    # infile: precipitation or other field (.nc) to be associated to the tracks
    # trackfile: full path to track file to be used
    # fieldname: name of the field to be added in the input file (as in the .nc file)
    # radius: radius of the area in which the field is avaraged
    # scaling: scaling factor for the field to be added
    # hourshift: controls the time of the tracks dates/. They will normally take the time as in infile.nc, but you may want to check for consistency with previous track file, and shift accordingly. 
    # cmip6: True if input file is from CMIP6, False if from ERA5
    # operation: mean, min, max
    # interpolation: bicubic-spline (no missing), nearest
    
    trackdata=track_indat(trackfile)

    # check infile exists
    if not os.path.exists(infile):
        raise Exception("Input file does not exist.")
  
    # read data charactheristics
    if cmip6==True:
        data = data_indat(infile,'cmip6')
    else:
        data = data_indat(infile,'era5')

    if fieldname not in data.vars:
        raise Exception("Invalid input variable type. Please input a file with the desired field.")
    nx, ny = data.get_nx_ny()

    print("Starting preprocessing add field.")
    print("Remove unnecessary variables.")
    infile_e = infile[:-3] + "_extr.nc"

    if not os.path.exists(infile_e):
        if "time_bnds" in data.vars:
            ncks = "time_bnds"
            if "lat_bnds" in data.vars:
                ncks += ",lat_bnds,lon_bnds"
            os.system("ncks -C -O -x -v " + ncks + " " + infile + " " + infile_e)
        elif "lat_bnds" in data.vars:
            os.system("ncks -C -O -x -v lat_bnds,lon_bnds " + infile + " " + infile_e)
        else:
            infile_e = infile 
    
    # fill missing values
    if missing==False: 
        infile_ef = infile_e[:-3] + "_filled.nc"
        if os.path.isfile(infile_ef):
            print("File without fillValue and missing_value already exists.")
        else:
            os.system("ncatted -a _FillValue,,d,, -a missing_value,,d,, " + infile_e +
                  " " + infile_ef)
            print("Filled/missing attributes removed") 
    else:
        # set missing values to 9999999999
        infile_ef = infile_e[:-3] + "_filled.nc"
        if os.path.isfile(infile_ef):
            print("File with fillValue and missing_value already exists.")
        else:
            os.system("cdo setmisstoc,1000000000000000000 " + infile_e + " " + infile_ef)
            print("Missing Values: forcing interplation method to nearest")
        interpolation="nearest"

    # setup input file
    if operation=="mean":
        inputfile_template=f"{Path.home()}/pyTRACK-CMIP6/track_wrapper/indat/template_addmean.in"
        interpolation="nearest" # not used, helps with code efficiency
    elif operation=="min" or operation=="max":
        inputfile_template=f"{Path.home()}/pyTRACK-CMIP6/track_wrapper/indat/template_addminmax.in"

    # check if trackfile already has added fields

    # revise NY
    nx, ny = data.get_nx_ny()
    if data.has_nh_pole():
        # remove one latitude grid point from ny (string)
        ny = str(int(ny)-1)
        sed_nh_string="-e 's:NH:n:' "
    else:
        sed_nh_string="-e '/NH/d' "

    if data.has_sh_pole():
        ny = str(int(ny)-1)
        sed_sh_string="-e 's:SH:n:' "
    else:
        sed_sh_string="-e '/SH/d' "

    if data.has_equator():
        sed_eq_string="-e 's:equator:n:' "
        ny = str(int(ny)-1)
    else:
        sed_eq_string="-e '/equator/d' "
    
    # if operation is equal to min or max
    sed_minmax_string="-e 's:minmax:0:' " # dummy
    if operation=="min":
        sed_minmax_string="-e 's:minmax:-1:' "
    
    if operation=="max":
        sed_minmax_string="-e 's:minmax:1:' "

    if missing==False:
        sed_missing_string="-e 's:missing:n:' -e '/miss1ing/d' -e '/miss2ing/d' "
    elif missing==True:
        sed_missing_string="-e 's:missing:y:' -e 's:miss1ing:1000000000:' -e 's:miss2ing:2:' "

    if interpolation=="spline":
        sed_interpolation_string=" -e 's:interpolationGeneral:0:' -e 's:interpolation:0:' -e 's:interp1:0:' -e 's:interp2:0.:' "
    elif interpolation=="nearest":
        sed_interpolation_string=" -e 's:interpolationGeneral:1:' -e 's:interpolation:1:' -e '/interp1/d' -e '/interp2/d' "

    nadds=trackdata.get_n_added_vars()
    if int(nadds) == 0:
        sed_center_string=" -e '/center/d' "
    elif int(nadds) > 0 and centering == 'default':
        sed_center_string=" -e 's:center:0:' "
    else:
        raise Exception("Centering on added fields not currenlty implemented")
    
    # prepare adapt input file
    radiusp=str(int(radius)+1)+".0"
    line1 = (
        f"sed -e 's:NX:{nx}:' "
        f"-e 's:NY:{ny}:' "
        f"-e 's:scaling:{scaling}:' "
        f"-e 's:radius:{radiusp} {radius}:' "
        f"{sed_nh_string}"
        f"{sed_sh_string}"
        f"{sed_eq_string}"
        f"{sed_minmax_string}"
        f"{sed_missing_string}"
        f"{sed_interpolation_string}"
        f"{sed_center_string}"
        f"-e 's:trackfilefullpath:{trackfile}:' "
        f"-e 's:ncfiletobeadded:{infile_ef}:' "
        f"{inputfile_template} > addprec.in"
    )
    print(line1)

    ext=str(random.randint(0, 100000))
    #line2=f"bin/track.linux -f {ext} < addprec.in > + addfield_{ext}.log 2>&1"
    #line2=f"bin/track.linux -f {ext} < addprec.in 1>/dev/null 2>&1"
    line2=f"bin/track.linux -f {ext} < addprec.in"

    # run adapt input file
    cwd = os.getcwd()
    os.chdir(str(Path.home()) + "/track-master")

    os.system(line1)
    os.system(line2)

    # filenames
    # input track filename
    trackfilename=os.path.basename(trackfile)

    # manage output
    trackfileout=f"{trackfile}.{fieldname}{int(float(radius))}{operation}"
    os.system(f"mv outdat/ff_trs.{ext}_addfld {trackfileout}")

     # output track filename and directory
    trackfileoutdir=os.path.dirname(trackfileout)
    trackfileoutname=os.path.basename(trackfileout)

    # steps to dates
    steps_to_dates(trackfileout, infile, hourshift=hourshift)

    # check dates consistency
    if os.path.exists(f"{trackfileoutdir}/dates/{trackfilename}"):
        command = f"sed -n '6p' {trackfileoutdir}/dates/{trackfilename} | awk '{{print $1}}'"
        old_date=subprocess.check_output(command, shell=True, text=True).strip()
        command = f"sed -n '6p' {trackfileoutdir}/dates/{trackfileoutname} | awk '{{print $1}}'"
        new_date=subprocess.check_output(command, shell=True, text=True).strip()
        if old_date != new_date:
            print("WARNING: Dates in the track file and in the added field file do not match. Please check. Consider using the hourshift option.")
    else:
        print("WARNING: No previoius consistent track file name in dates/ subfolder, for dates comparison. Please check.")
    
    # cleanup
    os.system(f"rm outdat/initial.{ext}")
    os.system(f"rm outdat/ff_trs.{ext}")
    os.system(f"rm outdat/ff_trs.{ext}.nc")

def subsample_timesteps(track_file, step, offset=0):
    # track_file: full path to track file to be used
    # step: interval of subsampline in time steps
    # offset: offset in time steps (0 no offset)

    cwd = os.getcwd()

    # directory with track file
    track_dir = os.path.dirname(track_file)
    track_name= os.path.basename(track_file)

    # create directory with subsample data
    if step==4 and offset==2:
        subsampledir=f"{track_dir}/subsampled_day12h/"
    else:
        subsampledir=f"{track_dir}/subsampled_S{step}_O{offset}/"
    os.system(f'mkdir -p {subsampledir}')

    # move to track-master
    os.chdir(str(Path.home()) + "/track-master")

    # prepare input file
    inputfile_template=f"{Path.home()}/pyTRACK-CMIP6/track_wrapper/indat/template_subsample_tsteps.in"
    ext=str(random.randint(0, 100000))
    line1 = (
        f"sed -e 's:step:{step}:' "
        f"-e 's:offset:{offset}:' "
        f"-e 's:ff_trs:{track_file}:' "
        f"{inputfile_template} > indat/subsample_tsteps_{ext}.in"
    )

    line2=f"bin/track.subsample -f {ext} < indat/subsample_tsteps_{ext}.in"

    # run adapt input file
    os.system(line1)
    os.system(line2)

    # move output file
    os.system(f"mv outdat/tr_trs.{ext}_filt {subsampledir}/{track_name}")

    # cleanup
    os.system(f"rm outdat/initial.{ext}")
    os.system(f"rm outdat/ff_trs.{ext}")
    os.system(f"rm outdat/ff_trs.{ext}.nc")
    return
    
    
def radial_maps(expm_dir,track_file,file_nc,namefield,sy=None,ly=None,intensity=0,rotate=0):
    
    track_file_list,sy,ly,ny=list_track_files(expm_dir, track_file, sy, ly)
    track_file=track_file_list[0]
    # compute composite radial map for a given track file and field

    cwd = os.getcwd()
    file_nc_name=os.path.basename(file_nc)
    track_file_dir=os.path.dirname(track_file)
    #expm_dir=os.path.dirname(track_file_dir)

    # read data charactheristics
    data=data_indat(file_nc)
    nx, ny = data.get_nx_ny()
    nxp=str(int(nx)+1)

    # prepare input file for radial map
    if intensity>0:
        sed_filter_intensity=f" -e 's:filter_intensity:y 0 2 {intensity} 1.0e+15 n n:' " 
    else:
        sed_filter_intensity=" -e 's:filter_intensity:n:' "

    if rotate==0:
        sed_rotate=" -e 's:rotate:n:' "
    elif rotate==1:
        sed_rotate=" -e 's:rotate:y 0 3:' "

    inputfile_template=f"{Path.home()}/pyTRACK-CMIP6/track_wrapper/indat/template_radial_map.in"
    line1 = (
        f"sed -e 's:NXP:{nxp}:' "
        f"-e 's:NY:{ny}:' "
        f"-e 's:file_map.nc:{file_nc_name}:' "
        f"-e 's:ff_trs:{track_file}:' "
        f"{sed_filter_intensity}"
        f"{sed_rotate}"
        f"{inputfile_template} > indat/radial_map.in"
    )
    
    # link file_nc of radial composite into indat
    os.system(f"ln -fs {file_nc} {str(Path.home())}/track-master/indat/")

    # running commands
    os.chdir(str(Path.home()) + "/track-master")
    print(line1)
    os.system(line1)

    # run track for radial map
    ext='radial'
    os.system(f"bin/track.linux -f {ext} < indat/radial_map.in")

    # prepare input file for tcident
    reg_file=f"{Path.home()}/track-master/outdat/ff_trs.{ext}_addfld_reg"
    tcident_template=f"{Path.home()}/pyTRACK-CMIP6/track_wrapper/indat/template_tcident_radialmaps.in"
    track_file_reg=f"{Path.home()}/track-master/outdat/ff_trs.{ext}"
    line2= (
        f"-e 's:ff_trs.reg:{reg_file}:' "
        f"-e 's:track_file:{track_file_reg}:' "
        f"-e 's:namefield:{namefield}:' "
        f"{tcident_template} > indat/tcident_radialmaps.in"
    )

    # run tcident
    os.system(f"sed {line2}")

    # move output
    print(expm_dir)
    os.system(f"mkdir -p {expm_dir}/radial_maps")

    os.chdir(f"{expm_dir}/radial_maps") 
    os.system(f"{Path.home()}/track-master/utils/bin/tcident < {Path.home()}/track-master/indat/tcident_radialmaps.in")
   
    # clean 
    os.system(f"mv {reg_file} {expm_dir}/radial_maps/")
    os.system(f"mv reg_avg.nc reg_avg_{namefield}_{intensity}.nc")
    os.system(f"rm timout.dat dir_speed.dat frmin.dat frmax.dat frange.dat fdif.dat track.dat nums.nc nums.dat reg_avg.dat")
    os.system(f"rm {Path.home()}/track-master/outdat/ff_trs.{ext}.nc")
    os.system(f"rm {Path.home()}/track-master/outdat/ff_trs.{ext}")
    os.system(f"rm {Path.home()}/track-master/outdat/initial.{ext}")



def radial_maps_2(expm_dir,track_file,file_nc,namefield,sy=None,ly=None,intensity=(None,None),rotate=0,missing=False,interpolation="spline",selection='all',ext=None):
    from natsort import natsorted
    import glob

    if intensity==(None,None):
        min_intensity = 0
        max_intensity = 1.0e+15
    else: 
        min_intensity,max_intensity=intensity

    # list available track files
    track_file_list,sy,ly,ny=list_track_files(expm_dir, track_file, sy, ly)

    # prepare input file for radial map
    if intensity != (None,None):
        sed_filter_intensity=f" -e 's:filter_intensity:y 0 2 {min_intensity} {max_intensity} n n:' " 
    else:
        sed_filter_intensity=" -e 's:filter_intensity:n:' "

    if ext==None:
        ext=[]

    if rotate==0:
        sed_rotate=" -e 's:rotate:n:' "
    elif rotate==1:
        sed_rotate=" -e 's:rotate:y 0 3:' "
        ext=f"{ext}_rot"

    if intensity != (None,None):
        extout=f"{ext}_I{min_intensity}-{max_intensity}"
    else:
        extout=ext

    # input template
    inputfile_template=f"{Path.home()}/pyTRACK-CMIP6/track_wrapper/indat/template_radial_map.in"
    tcident_template=f"{Path.home()}/pyTRACK-CMIP6/track_wrapper/indat/template_tcident_radialmaps.in"

    # loop over years to produce reg files
    reg_avg_list=[]
    years_list=[]
    iy=0
    yy=sy
    while yy<=ly:
        track_file_1=track_file_list[iy]
        file_nc_1=file_nc.replace("YYYY",str(yy))
        file_nc_name_1=os.path.basename(file_nc_1)

        # read data charactheristics
        data=data_indat(file_nc_1)
        nx, ny = data.get_nx_ny()
        nxp=str(int(nx)+1)

        if data.has_nh_pole():
            # remove one latitude grid point from ny (string)
            ny = str(int(ny)-1)
            sed_nh_string="-e 's:NH:n:' "
        else:
            sed_nh_string="-e '/NH/d' "

        if data.has_sh_pole():
            ny = str(int(ny)-1)
            sed_sh_string="-e 's:SH:n:' "
        else:
            sed_sh_string="-e '/SH/d' "

        if data.has_equator():
            sed_eq_string="-e 's:equator:n:' "
            ny = str(int(ny)-1)
        else:
            sed_eq_string="-e '/equator/d' "

        if missing==True:
            print('Forcing interpolation method to nearest')
            interpolation="nearest"

        if interpolation=='spline':
            sed_interpolation_string=" -e 's:interpolation:0:' -e 's:interp1:0:' -e 's:interp2:0.:' "
        elif interpolation=='nearest':
            # nearest interpolation
            sed_interpolation_string=" -e 's:interpolation:1:' -e '/interp1/d' -e '/interp2/d' "

        line1 = (
            f"sed -e 's:NXP:{nxp}:' "
            f"-e 's:NY:{ny}:' "
            f"{sed_nh_string}"
            f"{sed_sh_string}"
            f"{sed_eq_string}" 
            f"{sed_interpolation_string}" 
            f"-e 's:file_map.nc:{file_nc_name_1}:' "
            f"-e 's:ff_trs:{track_file_1}:' "
            f"{sed_filter_intensity}"
            f"{sed_rotate}"
            f"{inputfile_template} > indat/radial_map.in"
        )

        # link file_nc of radial composite into indat
        os.system(f"ln -fs {file_nc_1} {str(Path.home())}/track-master/indat/")

        # running commands
        os.chdir(str(Path.home()) + "/track-master")
        print(line1)
        os.system(line1)

        # run track for radial map
        os.system(f"bin/track.linux -f {ext} < indat/radial_map.in")
        os.system(f"rm indat/radial_map.in")
        
        # prepare input file for tcident
        reg_file=f"{Path.home()}/track-master/outdat/ff_trs.{ext}_addfld_reg"
        track_file_reg=f"{Path.home()}/track-master/outdat/ff_trs.{ext}"
        
        if selection == 'all':
            sed_ext_string = " -e 's:select:0:' "
        elif selection == 'singlestorms':
            sed_ext_string = " -e 's:select:1 Nstorm:' "
        
        line2= (
            f"-e 's:ff_trs.reg:{reg_file}:' "
            f"-e 's:track_file:{track_file_reg}:' "
            f"-e 's:namefield:{namefield}:' "
            f"{sed_ext_string}"
            f"{tcident_template} > indat/tcident_radialmaps.in"
        )

        # run tcident
        os.system(f"sed {line2}")
        
        # move output
        print(expm_dir)
        os.system(f"mkdir -p {expm_dir}/radial_maps")
        os.system(f"mkdir -p {expm_dir}/radial_maps/ff_trs")

        os.chdir(f"{expm_dir}/radial_maps") 

        if selection == 'all':
            os.system(f"{Path.home()}/track-master/utils/bin/tcident < {Path.home()}/track-master/indat/tcident_radialmaps.in")
        elif selection == 'singlestorms':
            for i in range(1, 56):
                os.system(f"sed 's:Nstorm:{i} {i}:' {str(Path.home())}/track-master/indat/tcident_radialmaps.in > {str(Path.home())}/track-master/indat/tcident_radialmaps_{i}.in")
                os.system(f"{Path.home()}/track-master/utils/bin/tcident < {Path.home()}/track-master/indat/tcident_radialmaps_{i}.in -s {i}")
                os.system(f"mv {Path.home()}/track-master/outdat/ff_trs.{ext}.tcident {expm_dir}/radial_maps/ff_trs/ff_trs.{extout}_{yy}.tcident")
                os.system(f"mv {expm_dir}/radial_maps/reg_avg.nc {expm_dir}/radial_maps/reg_storm{i}_{yy}.nc")
                os.system(f"rm {Path.home()}/track-master/outdat/initial.{ext}")
                os.system(f"rm timout.dat dir_speed.dat frmin.dat frmax.dat frange.dat fdif.dat track.dat nums.nc nums.dat reg_avg.dat")
                os.system(f"rm {Path.home()}/track-master/indat/tcident_radialmaps_{i}.in")
            
            # merge all singlestorms files into one file per year
            file_list = natsorted(glob.glob(f"{expm_dir}/radial_maps/reg_storm*_{yy}.nc"))
            print(file_list)
            file_string = " ".join([f for f in file_list])
            print(file_string)
            os.system(f"cdo copy {file_string} {expm_dir}/radial_maps/reg_singlestorms_{extout}_{namefield}_{yy}.nc")            
            os.system(f"rm {expm_dir}/radial_maps/reg_storm*_{yy}.nc")
            os.system(f"rm {Path.home()}/track-master/indat/tcident_radialmaps.in")

            #os.system(f"rm {Path.home()}/track-master/outdat/ff_trs.{ext}_addfld_reg") 
            #os.system(f"rm {Path.home()}/track-master/outdat/ff_trs.{ext}.tcident") 
            #os.system(f"rm {Path.home()}/track-master/outdat/ff_trs.{ext}")


        # clean and manage output
        if selection == 'all':
            #reg_file=f"{expm_dir}/radial_maps/ff_trs.{extout}_{namefield}_reg_{yy}"
            #avg_file=f"{expm_dir}/radial_maps/reg_avg_{extout}_{namefield}_reg_{yy}"
            os.system(f"mkdir -p {expm_dir}/radial_maps/ff_trs_reg")
            os.system(f"mv {Path.home()}/track-master/outdat/ff_trs.{ext}_addfld_reg ff_trs_reg/ff_trs.{extout}_{namefield}_reg_{yy}") 
            os.system(f"mv reg_avg.nc reg_avg_{extout}_{namefield}_reg_{yy}.nc")
            os.system(f"rm timout.dat dir_speed.dat frmin.dat frmax.dat frange.dat fdif.dat track.dat nums.nc nums.dat reg_avg.dat")
            os.system(f"rm {Path.home()}/track-master/outdat/initial.{ext}")
            os.system(f"rm {Path.home()}/track-master/outdat/ff_trs.{ext}.nc")
            os.system(f"rm {Path.home()}/track-master/outdat/ff_trs.{ext}")
        #os.system(f"rm {Path.home()}/track-master/outdat/ff_trs.radial.tcident")
            reg_avg_list.append(f"reg_avg_{extout}_{namefield}_reg_{yy}.nc")
            years_list.append(yy)
        yy+=1
        iy+=1

    if selection == 'all':
        # merge different years in one file
        datasets=[]
        merged_reg_avg_file=f"{expm_dir}/radial_maps/reg_avg_{extout}_{namefield}_reg_{sy}-{ly}.nc"

        for file, year in zip(reg_avg_list, years_list):
            ds = xr.open_dataset(file)

            # Add a new 'time' dimension with a single timestamp
            ds = ds.expand_dims('time')
            ds['time'] = [np.datetime64(f'{year}-01-01', 'ns')]

            datasets.append(ds)

        # Concatenate along the time dimension
        combined = xr.concat(datasets, dim='time')

        # Save to new file
        combined.to_netcdf(merged_reg_avg_file)

        # remove all files in rev_avg_list (except the merged one)
        for file in reg_avg_list:
            os.system(f"rm {file}")


def filt_trtrs(track_file, nsteps=8, intensity=0, ff_trs_out=None):
    # track_file: full path to track file to be used (expects tr_trs_*)
    # nsteps: minimum lifetime in track file (default 8, equal to 2 days for 6-hourly data)
    # ff_trs_out: output track file name (default ff2d)

    cwd = os.getcwd()

    # set ff_trs_out
    if ff_trs_out is None:
        if nsteps > 0:
            ff_trs_out=f"ff{int(nsteps/4)}d"
        if intensity>0:
            ff_trs_out=f"{ff_trs_out}{intensity}i"

    # directory with track file
    track_dir = os.path.dirname(track_file)
    track_name= os.path.basename(track_file)
    ff_trs_in=track_name.split('_',1)[0]
    track_name_out=track_name.replace(f"{ff_trs_in}_trs",f"{ff_trs_out}_trs")

    # move to track-master
    os.chdir(str(Path.home()) + "/track-master")

    # prepare input file
    inputfile_template=f"{Path.home()}/pyTRACK-CMIP6/track_wrapper/indat/template_trfilt_lifetime-intensity.in"
    ext=str(random.randint(0, 100000))
    line1 = (
        f"sed -e 's:nsteps:{nsteps}:' "
        f"-e 's:tr_trs:{track_file}:' "
        f"-e 's:intensity:{intensity}:' "
        f"{inputfile_template} > indat/trfilt_lifetime-intensity_{ext}.in"
    )

    line2=f"bin/track.linux -f {ext} < indat/trfilt_lifetime-intensity_{ext}.in"

    # run adapt input file
    os.system(line1)
    os.system(line2)

    # move output file
    os.system(f"mv outdat/ff_trs.{ext} {track_dir}/{track_name_out}")

    # cleanup
    os.system(f"rm outdat/initial.{ext}")
    os.system(f"rm outdat/ff_trs.{ext}.nc")
    return
    
