NAME = main
OBJ_DIR = build/obj
THOME ?= C:/t900
export THOME
PYTHON = python
ROM = bin/raycaster-objects.ngc
OBJS = $(OBJ_DIR)/src/entry.rel $(OBJ_DIR)/src/main.rel $(OBJ_DIR)/src/ray.rel $(OBJ_DIR)/src/dma1.rel
.PHONY: all
all: $(ROM)
$(OBJ_DIR)/%.rel: %.asm
	$(PYTHON) tools/build_utils.py asm $< $@
$(OBJ_DIR)/%.rel: %.c src/gen.h src/son.h src/son.inc src/font.h
	$(PYTHON) tools/build_utils.py compile $< $@ -Nb2
$(ROM): $(OBJS) ngpc.lcf Makefile
	$(PYTHON) tools/build_utils.py link main.abs ngpc.lcf $(OBJS)
	$(PYTHON) tools/build_utils.py s242ngp main.s24
	$(PYTHON) tools/build_utils.py copy main.ngp bin/main.ngc
	$(PYTHON) tools/mkheader.py bin/main.ngc 0x200040 RAYONS_OBJ
	$(PYTHON) tools/pad.py bin/main.ngc 4 $(ROM)
