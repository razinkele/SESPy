#!/usr/bin/env bash
# Build the sespy conda package from a release tag, verify it, and optionally
# upload it to an anaconda.org channel (default: razinka).
#
#   scripts/conda_publish.sh v1.23.0            # build + verify only
#   scripts/conda_publish.sh v1.23.0 --upload   # ...then upload to the channel
#
# The build source is `git archive <tag>`, never the working tree, so
# uncommitted or untracked files cannot leak into the package. If the tag
# predates the recipe (sespy < 1.24), the recipe is taken from this checkout.
#
# Needs: git, conda with conda-build (and anaconda-client for --upload), curl.
# Upload auth: ANACONDA_API_TOKEN in the environment, or a prior
# `anaconda login`. The token is never read from or written to a file here.
#
# Environment overrides:
#   SESPY_CONDA_CHANNEL  anaconda.org user/channel   (default razinka)
#   SESPY_CONDA_WORK     scratch directory           (default: a new temp dir)
#   SESPY_CONDA_EXE      conda executable            (default: conda)
#   SESPY_ANACONDA_EXE   anaconda-client executable  (default: anaconda)
set -euo pipefail

TAG="${1:-}"
UPLOAD=0
[ "${2:-}" = "--upload" ] && UPLOAD=1
case "$TAG" in
  v[0-9]*.[0-9]*.[0-9]*) ;;
  *) echo "usage: $0 vX.Y.Z [--upload]" >&2; exit 2 ;;
esac
VERSION="${TAG#v}"
CHANNEL="${SESPY_CONDA_CHANNEL:-razinka}"
# Not $CONDA: setup-miniconda exports CONDA as its install directory, and
# conda reads it, so leave it alone.
CONDA_BIN="${SESPY_CONDA_EXE:-conda}"
ANACONDA_BIN="${SESPY_ANACONDA_EXE:-anaconda}"
REPO="$(git -C "$(dirname "$0")/.." rev-parse --show-toplevel)"

git -C "$REPO" rev-parse -q --verify "refs/tags/$TAG^{commit}" >/dev/null \
  || { echo "!! tag $TAG not found locally (git fetch --tags)" >&2; exit 1; }
TAGGED_VERSION=$(git -C "$REPO" show "$TAG:pyproject.toml" | sed -n 's/^version = "\([^"]*\)"/\1/p' | head -1)
[ "$TAGGED_VERSION" = "$VERSION" ] \
  || { echo "!! $TAG has pyproject version $TAGGED_VERSION, expected $VERSION" >&2; exit 1; }

CODE=$(curl -s -o /dev/null -w '%{http_code}' "https://api.anaconda.org/release/$CHANNEL/sespy/$VERSION" || true)
if [ "$CODE" = "200" ]; then
  echo "==> sespy $VERSION is already on anaconda.org/$CHANNEL; nothing to do."
  exit 0
fi

WORK="${SESPY_CONDA_WORK:-$(mktemp -d)}"
mkdir -p "$WORK"
WORK="$(cd "$WORK" && pwd)"   # absolute: the import check below runs from inside it
SRC="$WORK/src-$VERSION"
OUT="$WORK/out"
ENV="$WORK/env-$VERSION"
rm -rf "$SRC" "$ENV"
mkdir -p "$SRC" "$OUT"

echo "==> exporting $TAG to $SRC"
git -C "$REPO" archive --format=tar "$TAG" | tar -x -C "$SRC"
if [ ! -f "$SRC/conda.recipe/meta.yaml" ]; then
  echo "==> $TAG has no conda.recipe; using the recipe from this checkout"
  cp -r "$REPO/conda.recipe" "$SRC/conda.recipe"
fi

echo "==> building (recipe tests run on the installed package)"
"$CONDA_BIN" build "$SRC/conda.recipe" -c conda-forge --override-channels \
  --output-folder "$OUT" --no-anaconda-upload
PKG=$("$CONDA_BIN" build "$SRC/conda.recipe" -c conda-forge --override-channels \
  --output-folder "$OUT" --output | tail -1)
[ -f "$PKG" ] || { echo "!! built package not found: $PKG" >&2; exit 1; }
echo "==> built $PKG"

echo "==> installing into a scratch env and importing"
"$CONDA_BIN" create -y -q -p "$ENV" -c "$OUT" -c conda-forge --override-channels \
  "sespy=$VERSION" "python=3.12" >/dev/null
# -I and a neutral working directory: a sespy source tree in the current
# directory (or on PYTHONPATH) must not shadow the installed package.
(cd "$WORK" && "$CONDA_BIN" run -p "$ENV" python -I -c \
  "import sespy, sespy.food_web, sespy.report; assert sespy.__version__ == '$VERSION', (sespy.__version__, sespy.__file__); assert 'site-packages' in sespy.__file__, sespy.__file__; print('import ok', sespy.__version__, sespy.__file__)")
rm -rf "$ENV" "$SRC"

if [ "$UPLOAD" = 1 ]; then
  echo "==> uploading to anaconda.org/$CHANNEL (label main)"
  "$ANACONDA_BIN" upload "$PKG" --user "$CHANNEL" --label main
  echo "==> done: conda install -c $CHANNEL -c conda-forge sespy=$VERSION"
else
  echo "==> verified, not uploaded. To publish:"
  echo "    $ANACONDA_BIN upload \"$PKG\" --user $CHANNEL --label main"
fi
