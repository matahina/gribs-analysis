#! /bin/bash

## IF LAUNCH FOR DL type
# $1 : Model (cfs / gefs / gem / fnmoc / ecmwf)
# $2 : Run (00 / 06 / 12 / 18) depending on Model
# $3 : Day ago (integer)
# $4 : Type (dl)
# $5 : Source (noaa / ecmwf / cmc)

## IF LAUNCH FOR STATS type
# $1 : Set (ens / cfs)
# $2 : Profile (as set in magic_config.ini)
# $3 : Day ago (integer)
# $4 : Type (stats)
# $5 : Source (noaa)

######################################
## Get Dir from where script is executed and Date to set correct pathways
######################################
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR" || exit 1

mkdir -p ongoing retry

exec 8>queue.lock
flock -x 8


test -f ../../spack/share/spack/setup-env.sh && . ../../spack/share/spack/setup-env.sh
test -f "spack load wgrib2" && spack load wgrib2

if [[ "$1" != "--worker" ]]; then
DATE=`date +%Y%m%d -d $3" day ago"`

str="$(ls ongoing | sort -n)"
if [[ -z "${str}" ]]
then
    str2="10"
else
    str2="`echo "$str" | tail -n1`"
    let str2++
fi

if [[ $4 == "stats" ]]
then
  sep=" " read -r -a profiles <<< "$2"

  for n in "${profiles[@]}"; do
    echo "$DIR/gribs_retry.sh $DIR/$5_$4.sh $1 $n $DATE & " >> "ongoing/$str2"
  done
    echo "wait" >> "ongoing/$str2"
    chmod +x "ongoing/$str2"
elif [[ $5 != "cmc" ]]
then
  sep=" " read -r -a models <<< "$1"

  for n in "${models[@]}"; do
    echo "$DIR/gribs_retry.sh $DIR/$5_$4.sh $n $2 $DATE & " >> "ongoing/$str2"
  done
    echo "wait" >> "ongoing/$str2"
    chmod +x "ongoing/$str2"
else
  echo "$DIR/gribs_retry.sh $DIR/$5_$4.sh $1 $2 $DATE" > "ongoing/$str2"
  chmod +x "ongoing/$str2"
fi


fi

# Remettre les commandes dont le délai est écoulé dans ongoing.
for file in retry/*; do
    [[ -f "$file" ]] || continue
    (( $(stat -c %Y "$file") > $(date +%s) )) && continue

    last=$(ls ongoing | sort -n | tail -n1)
    next=$(( ${last:-9} + 1 ))

    mv -- "$file" "ongoing/$next"
done

flock -u 8

exec 9>worker.lock
flock -n 9 || exit 0

while true; do
    flock -x 8
    str2=$(ls ongoing | sort -n | head -n1)
    flock -u 8

    [[ -n "$str2" ]] || break

    bash "ongoing/$str2"

    flock -x 8
    rm -- "ongoing/$str2"
    flock -u 8
done
