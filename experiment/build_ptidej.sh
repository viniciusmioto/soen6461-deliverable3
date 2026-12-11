#!/usr/bin/env bash
# Clone Ptidej at PR 521 and build the modules used by the measurement tests.
set -euo pipefail
export JAVA_HOME=/usr/lib/jvm/temurin-25-jdk-amd64
MVN=~/opt/apache-maven-3.9.16/bin/mvn
if [ ! -d ~/soen6461-d3/ptidej-Ptidej ]; then
  git clone https://github.com/ptidejteam/ptidej-Ptidej.git ~/soen6461-d3/ptidej-Ptidej
  git -C ~/soen6461-d3/ptidej-Ptidej fetch origin pull/521/head:pr-521
  git -C ~/soen6461-d3/ptidej-Ptidej checkout pr-521
fi
cd ~/soen6461-d3/ptidej-Ptidej
echo "[$(date -Is)] mvn validate (installs the libraries that are not on Maven Central)"
$MVN -B -ntp validate
echo "[$(date -Is)] build PADL Creator ClassFile and its dependencies (commit $(git rev-parse HEAD))"
$MVN -B -ntp -pl "PADL Creator ClassFile" -am -DskipTests install
echo "[$(date -Is)] build alternative-visitor (not a module of the root pom)"
cd alternative-visitor
$MVN -B -ntp -DskipTests install
echo "[$(date -Is)] done"
