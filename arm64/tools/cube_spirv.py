#!/usr/bin/env python3
"""Writes the two shaders of libc/cube.c as SPIR-V, the form in which Vulkan wants them: cube_spirv.py > cube_spv.h

Usually a compiler makes SPIR-V from GLSL. These two are so short that we can assemble them by hand, and the build needs no such compiler. In GLSL they would be:

  vertex:    layout (push_constant) uniform P { mat4 m; };              fragment:  layout (location = 0) in vec3 c;
             layout (location = 0) in vec3 p;                                      layout (location = 0) out vec4 o;
             layout (location = 1) in vec3 colour;                                 void main () { o = vec4 (c, 1); }
             layout (location = 0) out vec3 c;
             void main () { gl_Position = m * vec4 (p, 1); c = colour; }

A SPIR-V program is a row of instructions, each with its length and its number in the first 32 bit word. Everything (types, variables, results) has an ID.
"""
import struct
ids, words = {}, []
def I(x):                                       # an operand: a number, a text, or a name (a string that starts with %), which gets an ID
    if isinstance(x, int): return [x]
    if x[0] == '%': return [ids.setdefault(x, len(ids) + 1)]
    b = x.encode() + b'\0'
    b += b'\0' * (-len(b) % 4)
    return list(struct.unpack('<%dI' % (len(b) // 4), b))
def op(number, *operands):
    w = [v for x in operands for v in I(x)]
    words.append((len(w) + 1) << 16 | number); words.extend(w)

(Capability, MemoryModel, EntryPoint, ExecutionMode, Decorate, MemberDecorate) = (17, 14, 15, 16, 71, 72)
(TypeVoid, TypeFunction, TypeFloat, TypeInt, TypeVector, TypeMatrix, TypeStruct, TypePointer) = (19, 33, 22, 21, 23, 24, 30, 32)
(Constant, Variable, Load, Store, AccessChain, CompositeConstruct, CompositeExtract, MatrixTimesVector) = (43, 59, 61, 62, 65, 80, 81, 145)
(Function, Label, Return, FunctionEnd) = (54, 248, 253, 56)
(LOCATION, BUILTIN, BLOCK, COLMAJOR, MATRIXSTRIDE, OFFSET) = (30, 11, 2, 5, 7, 35)
(IN, OUT, PUSH) = (1, 3, 9)                     # storage classes

def types():
    op(TypeVoid, '%void'); op(TypeFunction, '%main_t', '%void')
    op(TypeFloat, '%float', 32); op(TypeVector, '%vec3', '%float', 3); op(TypeVector, '%vec4', '%float', 4)
    op(Constant, '%float', '%one', 0x3f800000)
    for name, cls, t in (('%in3', IN, '%vec3'), ('%out3', OUT, '%vec3'), ('%out4', OUT, '%vec4')): op(TypePointer, name, cls, t)
def begin(): op(Function, '%void', '%main', 0, '%main_t'); op(Label, '%entry')
def end(): op(Return); op(FunctionEnd)
def extend(result, vector):                     # vec4 (vector, 1)
    for i in range(3): op(CompositeExtract, '%float', result + str(i), vector, i)
    op(CompositeConstruct, '%vec4', result, result + '0', result + '1', result + '2', '%one')

def vertex():
    op(Capability, 1); op(MemoryModel, 0, 1)
    op(EntryPoint, 0, '%main', 'main', '%p', '%colour', '%position', '%c')
    op(Decorate, '%p', LOCATION, 0); op(Decorate, '%colour', LOCATION, 1); op(Decorate, '%c', LOCATION, 0); op(Decorate, '%position', BUILTIN, 0)
    op(Decorate, '%P', BLOCK); op(MemberDecorate, '%P', 0, COLMAJOR); op(MemberDecorate, '%P', 0, MATRIXSTRIDE, 16); op(MemberDecorate, '%P', 0, OFFSET, 0)
    types()
    op(TypeMatrix, '%mat4', '%vec4', 4); op(TypeStruct, '%P', '%mat4'); op(TypePointer, '%pushP', PUSH, '%P'); op(TypePointer, '%pushM', PUSH, '%mat4')
    op(TypeInt, '%int', 32, 1); op(Constant, '%int', '%zero', 0)
    op(Variable, '%in3', '%p', IN); op(Variable, '%in3', '%colour', IN); op(Variable, '%out3', '%c', OUT); op(Variable, '%out4', '%position', OUT); op(Variable, '%pushP', '%push', PUSH)
    begin()
    op(Load, '%vec3', '%pv', '%p'); extend('%p4', '%pv')
    op(AccessChain, '%pushM', '%mp', '%push', '%zero'); op(Load, '%mat4', '%m', '%mp')
    op(MatrixTimesVector, '%vec4', '%result', '%m', '%p4'); op(Store, '%position', '%result')
    op(Load, '%vec3', '%cv', '%colour'); op(Store, '%c', '%cv')
    end()

def fragment():
    op(Capability, 1); op(MemoryModel, 0, 1)
    op(EntryPoint, 4, '%main', 'main', '%c', '%o'); op(ExecutionMode, '%main', 7)          # origin: upper left
    op(Decorate, '%c', LOCATION, 0); op(Decorate, '%o', LOCATION, 0)
    types()
    op(Variable, '%in3', '%c', IN); op(Variable, '%out4', '%o', OUT)
    begin()
    op(Load, '%vec3', '%cv', '%c'); extend('%c4', '%cv'); op(Store, '%o', '%c4')
    end()

print('/* made by tools/cube_spirv.py: do not edit */')
for shader in (vertex, fragment):
    ids.clear(); words.clear()
    shader()
    code = [0x07230203, 0x00010000, 0, len(ids) + 1, 0] + words                            # magic number, version 1.0, who made it, number of IDs, 0
    print('static const uint32_t %s_spv[] = {' % shader.__name__)
    for i in range(0, len(code), 12): print('  ' + ' '.join('0x%x,' % w for w in code[i:i + 12]))
    print('};')
