NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/blit.rel
.PHONY: all
all: bin/voxel-oblique.ngc
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/monde.h src/sprites.h src/son.h src/son.inc src/font.h
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
bin/voxel-oblique.ngc: $(OBJS) ngpc.lcf Makefile build/tuiles.bin
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/main.ngc
	$(PYTHON) tools/mkheader.py bin/main.ngc 0x200040 VOXEL_OBLIQ
	$(PYTHON) tools/pad.py bin/main.ngc 8 bin/voxel-oblique.ngc
	$(PYTHON) tools/put_tex.py build/haut.bin bin/voxel-oblique.ngc 0x30000
	$(PYTHON) tools/put_tex.py build/carte.bin bin/voxel-oblique.ngc 0x40000
	$(PYTHON) tools/put_tex.py build/pal.bin bin/voxel-oblique.ngc 0x48000
	$(PYTHON) tools/put_tex.py build/tuiles.bin bin/voxel-oblique.ngc 0x50000
