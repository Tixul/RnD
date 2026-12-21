NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/dma2.rel $(OBJ_DIR)/src/zm.rel $(OBJ_DIR)/src/mix.rel
.PHONY: all
all: bin/plein-gaz.ngc
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/assets.h src/font.h src/son.h src/son.inc
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
bin/plein-gaz.ngc: $(OBJS) ngpc.lcf Makefile build/tex.bin
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/plein-gaz.ngc
	$(PYTHON) tools/mkheader.py bin/plein-gaz.ngc 0x200040 PLEINGAZ
	$(PYTHON) tools/pad.py bin/plein-gaz.ngc 4 bin/plein-gaz.ngc
	$(PYTHON) tools/put_tex.py build/tex.bin bin/plein-gaz.ngc 0x30000
