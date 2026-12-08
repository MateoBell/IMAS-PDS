# this file expects to be run from the 'local_installs' folder
set -euo pipefail # stop if anything doesn't work

# TORAX_URL=${1:-"https://github.com/iterorganization/TORAX-MUSCLE3.git"}
# BRANCH_TORAX=${2:-"develop"}
TORAX_URL=${1:-"https://github.com/MateoBell/TORAX-MUSCLE3.git"}
BRANCH_TORAX=${2:-"feature/core_sources_output"}

module purge
module load Python
module load CMake/3.27.6-GCCcore-13.2.0 UDA

source "$(dirname "${BASH_SOURCE[0]}")/ensure_uv.sh"

if [[ ! -d "TORAX-MUSCLE3/.git" ]]; then
  git clone "$TORAX_URL" TORAX-MUSCLE3
fi
cd TORAX-MUSCLE3
git fetch --quiet origin
git checkout $BRANCH_TORAX
if [[ ! -d venv ]]; then
  "$UV" venv ./venv
fi
. venv/bin/activate
"$UV" pip install -e .
# TORAX-MUSCLE3's pyproject.toml allows muscle3>=0.10 (pulling 0.11.0 + ymmsl>=0.17.1
# where Operator.NONE was removed); pin both to match the 0.10.0 PDS manager.
"$UV" pip install --no-config --reinstall "muscle3==0.10.0" "ymmsl==0.17.0"
echo "  muscle3 version: $("$UV" pip show muscle3 | grep '^Version')"
echo "  ymmsl version:   $("$UV" pip show ymmsl | grep '^Version')"
deactivate
module purge
cd ..
