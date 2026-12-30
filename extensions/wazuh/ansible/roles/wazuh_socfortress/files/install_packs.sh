#!/bin/bash
# Usage : install_packs.sh <folder of the SOCFortress repository> <pack> [<pack>...]
# Install the rules, decoders and lists of the packs in the wazuh manager. If the manager does not accept them, the previous
# content is restored and the script exits with 1.
set -u

OSSEC=/var/ossec
MANIFEST=$OSSEC/etc/goad_socfortress.files   # files installed by the previous execution
BACKUP=/opt/wazuh/rules_backup.tar.gz
SOURCE=$1
shift

declare -A files   # destination -> source
for pack in "$@"; do
    [ -d "$SOURCE/$pack" ] || { echo "ERROR: the pack $pack does not exist"; exit 1; }
    while IFS= read -r file; do
        case "$(basename "$file")" in
            *decoder*) files["etc/decoders/$(basename "$file")"]=$file ;;
            *) files["etc/rules/$(basename "$file")"]=$file ;;
        esac
    done < <(find "$SOURCE/$pack" -maxdepth 1 -name '*.xml')
done

# lists used by the rules
lists=$(grep -ohE 'etc/lists/[A-Za-z0-9_-]+' "${files[@]}" | sort -u)
for list in $lists; do
    file=$(find "$SOURCE" -type f -name "$(basename "$list")" -not -path '*/.git/*' | head -n 1)
    [ -n "$file" ] && files["$list"]=$file
done

# never replace a file that was not installed by this script
for destination in "${!files[@]}"; do
    if [ -e "$OSSEC/$destination" ] && ! grep -qxF "$destination" "$MANIFEST" 2>/dev/null; then
        echo "ERROR: $OSSEC/$destination already exists and was not installed by this script"
        exit 1
    fi
done

healthy() {
    for _ in $(seq 1 30); do
        status=$($OSSEC/bin/wazuh-control status)
        if grep -q 'wazuh-analysisd is running' <<< "$status" && grep -q 'wazuh-remoted is running' <<< "$status"; then
            return 0
        fi
        sleep 2
    done
    return 1
}

restore() {
    echo "ERROR: $1"
    echo "The previous rules are restored"
    rm -rf $OSSEC/etc/rules $OSSEC/etc/decoders $OSSEC/etc/lists
    tar -xzpf $BACKUP -C $OSSEC
    systemctl restart wazuh-manager
    healthy && echo "The manager is running with the previous rules" || echo "ERROR: the manager does not start"
    exit 1
}

tar -czpf $BACKUP -C $OSSEC etc/rules etc/decoders etc/lists etc/ossec.conf || exit 1

if [ -f $MANIFEST ]; then
    while IFS= read -r destination; do rm -f "${OSSEC:?}/$destination"; done < $MANIFEST
fi
for destination in "${!files[@]}"; do
    install -o wazuh -g wazuh -m 0660 "${files[$destination]}" "$OSSEC/$destination" || restore "$destination can not be copied"
done
for list in $lists; do
    grep -q "<list>$list</list>" $OSSEC/etc/ossec.conf \
        || sed -i "0,\|<list>etc/lists/audit-keys</list>|s||&\n    <list>$list</list>|" $OSSEC/etc/ossec.conf
done

check=$($OSSEC/bin/wazuh-analysisd -t 2>&1) || restore "the rules are not valid : $(grep -E 'ERROR|CRITICAL' <<< "$check" | tail -n 3)"
# 7612 : two rules with the same id, one of them is ignored
if grep -q '(7612)' <<< "$check"; then
    restore "some rules use the same id : $(grep '(7612)' <<< "$check" | head -n 3)"
fi

systemctl restart wazuh-manager && healthy || restore "the manager does not start with the new rules"

printf '%s\n' "${!files[@]}" | sort > $MANIFEST
# 7619 : exclusions for the packs that are not installed
echo "${#files[@]} files installed, $(grep -c '(7619)' <<< "$check") rules ignored because they complete packs that are not installed"
