NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/m7.rel $(OBJ_DIR)/src/dma2.rel
.PHONY: all
all: bin/virage.ngc
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/assets.h src/son.h src/son.inc
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
bin/virage.ngc: $(OBJS) ngpc.lcf Makefile build/tex.bin build/rows.bin build/tex4.bin
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/virage.ngc
	$(PYTHON) tools/mkheader.py bin/virage.ngc 0x200040 VIRAGE
	$(PYTHON) tools/pad.py bin/virage.ngc 4 bin/virage.ngc
	$(PYTHON) tools/put_tex.py build/tex.bin bin/virage.ngc 0x30000
	$(PYTHON) tools/put_tex.py build/rows.bin bin/virage.ngc 0x40000
	$(PYTHON) tools/put_tex.py build/tex4.bin bin/virage.ngc 0x50000
