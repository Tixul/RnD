NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/m7.rel $(OBJ_DIR)/src/dma2.rel
.PHONY: all
all: bin/mode7-60fps.ngc
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/image.h src/font.h
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
bin/mode7-60fps.ngc: $(OBJS) ngpc.lcf Makefile build/tex.bin build/rows.bin build/tex4.bin
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/main.ngc
	$(PYTHON) tools/mkheader.py bin/main.ngc 0x200040 MODE7FLU
	$(PYTHON) tools/pad.py bin/main.ngc 4 bin/mode7-60fps.ngc
	$(PYTHON) tools/put_tex.py build/tex.bin bin/mode7-60fps.ngc 0x30000
	$(PYTHON) tools/put_tex.py build/rows.bin bin/mode7-60fps.ngc 0x40000
	$(PYTHON) tools/put_tex.py build/tex4.bin bin/mode7-60fps.ngc 0x50000
