NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/vox.rel $(OBJ_DIR)/src/dma2.rel
.PHONY: all
all: bin/voxel-flight.ngc
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/data.h
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
bin/voxel-flight.ngc: $(OBJS) ngpc.lcf Makefile build/hm.bin build/near.bin build/far.bin build/page.bin
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/main.ngc
	$(PYTHON) tools/mkheader.py bin/main.ngc 0x200040 VOXEL_VOL
	$(PYTHON) tools/pad.py bin/main.ngc 4 bin/voxel-flight.ngc
	$(PYTHON) tools/put_tex.py build/hm.bin bin/voxel-flight.ngc 0x10000
	$(PYTHON) tools/put_tex.py build/near.bin bin/voxel-flight.ngc 0x20000
	$(PYTHON) tools/put_tex.py build/far.bin bin/voxel-flight.ngc 0x30000
	$(PYTHON) tools/put_tex.py build/page.bin bin/voxel-flight.ngc 0x40000
	$(PYTHON) tools/put_tex.py build/rows.bin bin/voxel-flight.ngc 0x50000
