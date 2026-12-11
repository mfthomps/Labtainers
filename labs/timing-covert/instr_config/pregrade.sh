#!/bin/bash
#
# pregrade.sh -- runs on the grade container before assessment.
#
# This lab needs no artifact pre-processing: every graded value is printed to
# program stdout (captured automatically by Labtainers) and parsed directly by
# results.config. The script is intentionally a no-op and exits cleanly.
#
# $1 = student home directory, $2 = destination dir (includes container name)
exit 0
