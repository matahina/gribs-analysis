#!/usr/bin/python3
import configparser
import urllib.request
import urllib.parse
import time
from ecmwf.opendata import Client
import pandas as pd
from pathlib import Path
import cfgrib
pd.options.mode.chained_assignment = None # comment to get all warnings
import os
import xarray as xr
import math
import threading
import traceback
import shutil
import socket


class DownloadThread(threading.Thread):
    def run(self):
        self.error = None
        try:
            super().run()
        except Exception as exc:
            self.error = exc

    def join(self, *args, **kwargs):
        super().join(*args, **kwargs)
        if self.error is not None:
            raise self.error


def get_ens(da_url, da_name, model_date, model_name):
    temporary = da_name + ".part"
    attempt = 0

    while True:
        attempt += 1

        try:
            with urllib.request.urlopen(da_url, timeout=120) as response:
                expected = response.headers.get("Content-Length")

                with open(temporary, "wb") as output:
                    shutil.copyfileobj(response, output)

            size = os.path.getsize(temporary)

            if size == 0:
                raise IOError("Empty download")

            if expected is not None and size != int(expected):
                raise IOError("Incomplete download")

            os.replace(temporary, da_name)
            return

        except Exception as exc:
            if isinstance(exc, urllib.error.HTTPError) and exc.code in (302, 403, 404):
                max_attempts = 6
                delay = 600
            else:
                max_attempts = 5
                delay = 60

            with open("../logs/" + model_date + ".log", "a") as errlog:
                errlog.write(
                    f"{model_name} {da_name}: attempt {attempt}/{max_attempts}\n"
                )
                traceback.print_exc(file=errlog)

                if attempt < max_attempts:
                    errlog.write(f"Will retry in {delay} seconds\n")

            if os.path.exists(temporary):
                os.remove(temporary)

            if attempt >= max_attempts:
                raise

            time.sleep(delay)


def get_ecmwf(the_model, the_source, model_date, model_run, the_steps, the_params, the_levels, the_target):
    import traceback

    for attempt in range(1, 6):
        try:
            client = Client(
                model=the_model,
                source=the_source,
                maximum_retries=1,
                retry_after=30
            )

            original_request = client.session.request

            def request(*args, **kwargs):
                if kwargs.get("timeout") is None:
                    kwargs["timeout"] = (30, 120)
                return original_request(*args, **kwargs)

            client.session.request = request

            return client.retrieve(
                date=model_date,
                time=model_run,
                step=the_steps,
                stream="enfo",
                type="pf",
                param=the_params,
                levelist=the_levels,
                target=the_target,
            )

        except Exception:
            with open("../logs/" + model_date + ".log", "a") as errlog:
                errlog.write(f"{the_model} {the_target}: attempt {attempt}/5\n")
                traceback.print_exc(file=errlog)

            if attempt == 5:
                raise

            time.sleep(60)


def north(lat):
    result = (round(float(lat) * 2) / 2 )
    if result > 90:
        result = 90
    return str(result)
def south(lat):
    result = (round(float(lat) * 2) / 2 )-0.5
    if result < -90:
        result = -90
    return str(result)
def west_east(lon,we):
    result_west = (round(float(lon) * 2) / 2 )-0.5
    if result_west < 0:
        result_west = 0
    result_east = (round(float(lon) * 2) / 2 )
    if result_east > 360:
        result_east = 360
    if we == "w":
        return str(result_west)
    if we == "e":
        return str(result_east)


def data_ens_ai(sc,ech,model_date,model_name,model_run,profiles):
    print("sc: "+str(sc))
    donneesrun = pd.DataFrame({'runs': [], 'dates': [], 'profile': [], 'geop': [], 'tempalt': [], 'geop': [], 'tempalt': []})
    grbfile_a = "%s_%s_pres_%03d_%03d.grib2" % (
                        model_date,
                        model_run,
                        sc,
                        ech)
    grbfile_b = "%s_%s_sfc_%03d_%03d.grib2" % (
                        model_date,
                        model_run,
                        sc,
                        ech)


    if Path(grbfile_a).is_file() and Path(grbfile_b).is_file():
        if os.path.getsize(grbfile_a) > 0 and os.path.getsize(grbfile_b) > 0 :
            try:
                ds_grib_a = xr.merge(cfgrib.open_datasets(grbfile_a), combine_attrs='override', compat='override', join='outer')
                ds_grib_b = xr.merge(cfgrib.open_datasets(grbfile_b), combine_attrs='override', compat='override', join='outer')

                for prof_name, location in profiles.items():
                    try:
                        var_hgt = float(ds_grib_a.gh.sel(longitude=location[1], latitude=location[0], isobaricInhPa=500, method='nearest').data) /10
                    except:
                        var_hgt = None
                    try:
                        var_talt = float(ds_grib_a.t.sel(longitude=location[1], latitude=location[0], isobaricInhPa=850, method='nearest').data) - 273.15
                    except:
                        var_talt = None
                    try:
                        var_tsol = float(ds_grib_b.t2m.sel(longitude=location[1], latitude=location[0], method='nearest').data) - 273.15
                    except:
                        var_tsol = None
                    try:
                        var_pp = float(ds_grib_b.tp.sel(longitude=location[1], latitude=location[0], method='nearest').data)
                    except:
                        var_pp = None
                    try:
                        var_date_a = pd.to_datetime(ds_grib_a.sel(longitude=location[1], latitude=location[0], method='nearest').coords['valid_time'].data, format='%Y-%m-%d %H:%M:%s')
                    except:
                        var_date_a = None
                    try:
                        var_date_b = pd.to_datetime(ds_grib_b.sel(longitude=location[1], latitude=location[0], method='nearest').coords['valid_time'].data, format='%Y-%m-%d %H:%M:%s')
                    except:
                        var_date_b = None
                    try:
                        var_run_a = str(pd.to_datetime(ds_grib_a.sel(longitude=location[1], latitude=location[0], method='nearest').coords['time'].data, format='%Y-%m-%d %H:%M:%s'))+ " sc%02d" % (sc)
                    except:
                        var_run_a = None
                    try:
                        var_run_b = str(pd.to_datetime(ds_grib_a.sel(longitude=location[1], latitude=location[0], method='nearest').coords['time'].data, format='%Y-%m-%d %H:%M:%s'))+ " sc%02d" % (sc)
                    except:
                        var_run_b = None

                    try:
                        newdata_a = pd.DataFrame({'runs': [var_run_a], 'dates': [var_date_a], 'profile': [prof_name], 'geop': [var_hgt], 'tempalt': [var_talt]})

                        newdata_b = pd.DataFrame({'runs': [var_run_b], 'dates': [var_date_b], 'profile': [prof_name], 'tempsol': [var_tsol], 'precs': [var_pp]})

                        newdata = pd.merge(newdata_a, newdata_b, on=["runs", "dates", "profile"], how = 'outer')
                    except:
                        newdata = pd.DataFrame({'runs': [], 'dates': [], 'profile': [], 'geop': [], 'tempalt': [], 'tempsol': [], 'precs': []})

                    frames = [donneesrun,newdata]
                    try:
                        new_donneesrun = pd.concat([df for df in frames if not df.empty], ignore_index=True)
                        donneesrun = new_donneesrun
                    except:
                        pass
            except:
                pass
    return (sc,donneesrun)




def data_ens(sc,ech,model_date,model_name,model_run,profiles):
    print("sc: "+str(sc))
    donneesrun = pd.DataFrame({'runs': [], 'dates': [], 'profile': [], 'geop': [], 'tempalt': [], 'tempsol': [], 'precs': []})
    grbfile = "%s_%s_%03d_%03d.grb2" % (
                        model_date,
                        model_run,
                        sc,
                        ech)


    if Path(grbfile).is_file():
        if os.path.getsize(grbfile) > 0:
            try:
                ds_grib = xr.merge(cfgrib.open_datasets(grbfile), combine_attrs='override', compat='override', join='outer')

                for prof_name, location in profiles.items():
                    try:
                        var_hgt = float(ds_grib.gh.sel(longitude=location[1], latitude=location[0], isobaricInhPa=500, method='nearest').data) /10
                    except:
                        var_hgt = None
                    try:
                        var_talt = float(ds_grib.t.sel(longitude=location[1], latitude=location[0], isobaricInhPa=850, method='nearest').data) - 273.15
                    except:
                        var_talt = None
                    try:
                        var_tsol = float(ds_grib.t2m.sel(longitude=location[1], latitude=location[0], method='nearest').data) - 273.15
                    except:
                        var_tsol = None
                    try:
                        var_pp = float(ds_grib.tp.sel(longitude=location[1], latitude=location[0], method='nearest').data)
                    except:
                        var_pp = None
                    try:
                        var_date = pd.to_datetime(ds_grib.sel(longitude=location[1], latitude=location[0], method='nearest').coords['valid_time'].data, format='%Y-%m-%d %H:%M:%s')
                    except:
                        var_date = None
                    try:
                        var_run = str(pd.to_datetime(ds_grib.sel(longitude=location[1], latitude=location[0], method='nearest').coords['time'].data, format='%Y-%m-%d %H:%M:%s'))+ " sc%02d" % (sc)
                    except:
                        var_run = None

                    try:
                        newdata = pd.DataFrame({'runs': [var_run], 'dates': [var_date], 'profile': [prof_name], 'geop': [var_hgt], 'tempalt': [var_talt], 'tempsol': [var_tsol], 'precs': [var_pp]})
                    except:
                        newdata = pd.DataFrame({'runs': [], 'dates': [], 'profile': [], 'geop': [], 'tempalt': [], 'tempsol': [], 'precs': []})

                    frames = [donneesrun,newdata]
                    try:
                        new_donneesrun = pd.concat([df for df in frames if not df.empty], ignore_index=True)
                        donneesrun = new_donneesrun
                    except:
                        pass
            except:
                pass
    return (sc,donneesrun)
