NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/vox.rel $(OBJ_DIR)/src/dma2.rel
.PHONY: all
all: bin/voxel-mix.ngc
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/data.h src/son_chasse.h src/son.inc src/mix.h
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
bin/voxel-mix.ngc: $(OBJS) ngpc.lcf Makefile build/worlds.bin build/page.bin build/frames.bin
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/main.ngc
	$(PYTHON) tools/mkheader.py bin/main.ngc 0x200040 VOXELMIX
	$(PYTHON) tools/pad.py bin/main.ngc 16 bin/voxel-mix.ngc
	$(PYTHON) tools/put_tex.py build/worlds.bin bin/voxel-mix.ngc 0x10000
	$(PYTHON) tools/put_tex.py build/page.bin bin/voxel-mix.ngc 0xD0000
	$(PYTHON) tools/put_tex.py build/rows.bin bin/voxel-mix.ngc 0xE0000
	$(PYTHON) tools/put_tex.py build/frames.bin bin/voxel-mix.ngc 0xE2000
	$(PYTHON) tools/put_tex.py build/ramps.bin bin/voxel-mix.ngc 0xF0000
	$(PYTHON) tools/put_tex.py build/light.bin bin/voxel-mix.ngc 0xF2000
	$(PYTHON) tools/put_tex.py build/pcm.bin bin/voxel-mix.ngc 0x100000
	$(PYTHON) tools/put_tex.py build/boss.bin bin/voxel-mix.ngc 0x120000
