#!/bin/bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE="$(cd "$DIR/../.." && pwd)"

DATA="$BASE/data"
VAULT="$BASE/vault"

DAYS=90
DRY_RUN=1

while (( $# )); do
    case "$1" in
        --days)
            DAYS="${2:?Nombre de jours manquant}"
            shift 2
            ;;
        --dry-run)
            DRY_RUN=1
            shift
            ;;
        --apply)
            DRY_RUN=0
            shift
            ;;
        *)
            echo "Option inconnue : $1" >&2
            exit 1
            ;;
    esac
done

if [[ ! "$DAYS" =~ ^[0-9]+$ ]] || (( DAYS < 30 )); then
    echo "Rétention minimale : 30 jours." >&2
    exit 1
fi

CUTOFF="$(date -d "$DAYS days ago" +%Y%m%d)"

echo "Date limite : $CUTOFF"
echo "Simulation : $DRY_RUN"

declare -A SEEN

for MODEL in cfs gefs aigefs gem fnmoc ecmwf ifs aifs logs; do

    [[ -d "$DATA/$MODEL" ]] || continue

    SOURCE="$(realpath "$DATA/$MODEL")"

    # Ne pas traiter deux fois un dossier physique
    # (alias IFS / ECMWF).
    [[ -z "${SEEN[$SOURCE]:-}" ]] || continue
    SEEN[$SOURCE]=1

    while IFS= read -r -d '' FILE; do

        NAME="${FILE##*/}"

        # Utiliser la date du run, pas le mtime.
        [[ "$NAME" =~ (20[0-9]{6}) ]] || continue
        RUN_DATE="${BASH_REMATCH[1]}"

        [[ "$RUN_DATE" < "$CUTOFF" ]] || continue

        DEST="$VAULT/$MODEL/$NAME"

        if [[ -e "$DEST" || -L "$DEST" ]]; then
            echo "CONFLIT : $DEST" >&2
            continue
        fi

        if (( DRY_RUN )); then
            printf 'ARCHIVE : %s -> %s\n' "$FILE" "$DEST"
        else
            mkdir -p "$VAULT/$MODEL"
            mv -n -- "$FILE" "$DEST"
        fi

    done < <(
        find "$SOURCE" -maxdepth 1 -type f \
            \( -name '*.csv' \
            -o -name '*.pdf' \
            -o -name '*.png' \
            -o -name '*.log' \) \
            -print0
    )

done
