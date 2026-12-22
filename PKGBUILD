# Build the current checkout or an unpacked source ZIP, including private branches.
pkgname=zemos
pkgver=0.1.0
pkgrel=1
pkgdesc='Field PDA with a local archive, desktop launchers and Steam shortcuts'
arch=('any')
url='https://github.com/ThreeOneOne/ZEMOS'
depends=('python>=3.10' 'python-gobject' 'gtk4>=4.8' 'gdk-pixbuf2' 'librsvg' 'adwaita-icon-theme')
makedepends=('python-build' 'python-installer' 'python-setuptools' 'python-wheel')
optdepends=(
    'steam: handle steam:// links with the native Steam client'
    'flatpak: launch exported Flatpak desktop entries'
)

prepare() {
    # Stage only files used by the wheel. No second checkout or GitHub token is needed.
    install -Dm644 "$startdir/pyproject.toml" "$srcdir/pyproject.toml"
    install -Dm644 -t "$srcdir/zemos" "$startdir"/zemos/*.py "$startdir/zemos/style.css"
    install -Dm644 -t "$srcdir/zemos/assets" "$startdir"/zemos/assets/*.svg
    install -Dm644 -t "$srcdir/data" "$startdir/data/io.github.ThreeOneOne.ZEMOS.desktop"
}

build() {
    python -m build --wheel --no-isolation
}

package() {
    python -m installer --destdir="$pkgdir" "dist/zemos_pda-$pkgver-py3-none-any.whl"
    install -Dm644 data/io.github.ThreeOneOne.ZEMOS.desktop \
        "$pkgdir/usr/share/applications/io.github.ThreeOneOne.ZEMOS.desktop"
    install -Dm644 zemos/assets/zemos.svg \
        "$pkgdir/usr/share/icons/hicolor/scalable/apps/io.github.ThreeOneOne.ZEMOS.svg"
}
