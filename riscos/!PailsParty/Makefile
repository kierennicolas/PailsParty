# Makefile for Pail's Party (Norcroft C, AMU)
# Set the current directory to !PailsParty and type: amu
#
# If !CoreUtils is installed its "link" alias gets in the way.
# Use the Build file instead, or type  Unset Alias$link  first.

!RunImage: o.main
	link -o !RunImage o.main C:o.stubs

o.main: c.main
	cdir o
	cc -c -IC: -o o.main c.main
