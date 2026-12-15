#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import sys
import tarfile
import argparse
from pathlib import Path

# Add Pentoo scripts directory to path if gradle_dependencies.py is elsewhere
# sys.path.insert(0, "/var/db/repos/pentoo/scripts")
import gradle_dependencies


EBUILD_TEMPLATE = """# Copyright 1999-2026 Gentoo Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

DESCRIPTION="{description}"
HOMEPAGE="{homepage}"
SRC_URI="
	{upstream_url}
	https://gentoo.org{deps_tarball}
"

LICENSE="Apache-2.0"
SLOT="0"
KEYWORDS="~amd64"

BDEPEND="
	dev-java/gradle-bin
	virtual/jdk:21
"
RDEPEND="
	virtual/jre:21
"

src_prepare() {{
	default
	# Point build.gradle to the unpacked offline 'dependencies' folder
	# Ensure build.gradle checks System.properties['build.network_access']
	eapply_user
}}

src_compile() {{
	gradle --offline --no-daemon -g "${{T}}/gradle_home" {gradle_task} || die "Gradle build failed"
}}

src_install() {{
	# TODO: Install built artifacts from build/libs or build/distributions
	einstalldocs
}}
"""


def pack_dependencies(repo_dir: Path, output_tar: Path):
    """Compress the generated Maven-structured dependencies directory."""
    print(f"[*] Packing {repo_dir} into {output_tar}...")
    with tarfile.open(output_tar, "w:xz") as tar:
        tar.add(repo_dir, arcname="dependencies")
    print(f"[+] Created {output_tar}")


def generate_ebuild(args, deps_tarball_name: str):
    """Write a boilerplate ebuild configured for offline Gradle execution."""
    ebuild_filename = f"{args.pn}-{args.pv}.ebuild"
    content = EBUILD_TEMPLATE.format(
        description=args.description,
        homepage=args.homepage,
        upstream_url=args.src_uri,
        deps_tarball=deps_tarball_name,
        gradle_task=args.task,
    )
    with open(ebuild_filename, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"[+] Generated boilerplate ebuild: {ebuild_filename}")


def main():
    parser = argparse.ArgumentParser(
        description="Wrapper around Pentoo's gradle_dependencies.py to generate offline tarballs and boilerplate ebuilds."
    )
    parser.add_argument("--pn", required=True, help="Package name (e.g., ghidra)")
    parser.add_argument("--pv", required=True, help="Package version (e.g., 11.2)")
    parser.add_argument("--task", default="build", help="Gradle task to run (default: build)")
    parser.add_argument("--src-uri", default="https://example.com{P}.tar.gz", help="Upstream SRC_URI")
    parser.add_argument("--homepage", default="https://example.com", help="Project HOMEPAGE")
    parser.add_argument("--description", default="Gradle-based Java application", help="Package DESCRIPTION")
    parser.add_argument("--skip-fetch", action="store_true", help="Skip running gradle_dependencies if dependencies/ already exists")
    args = parser.parse_args()

    project_dir = Path.cwd()
    repo_dir = project_dir / "dependencies"
    deps_tarball_name = f"{args.pn}-{args.pv}-deps.tar.xz"

    if not args.skip_fetch:
        print(f"[*] Running gradle_dependencies.main(['{sys.argv[0]}', '{args.task}'])...")
        # Override sys.argv and __file__ context so gradle_dependencies writes to current project_dir
        gradle_dependencies.__file__ = str(project_dir / "gradle_dependencies.py")
        sys.argv = ["gradle_dependencies.py", args.task]
        rc = gradle_dependencies.main(sys.argv)
        if rc != 0:
            sys.exit(rc)

    if not repo_dir.is_dir():
        print(f"[-] Error: {repo_dir} was not created. Check your build.gradle repositories block.", file=sys.stderr)
        sys.exit(1)

    pack_dependencies(repo_dir, project_dir / deps_tarball_name)
    generate_ebuild(args, deps_tarball_name)


if __name__ == "__main__":
    main()
