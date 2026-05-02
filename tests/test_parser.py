"""Tests for language parsers."""

import unittest

from codegraph.graph import NodeType
from codegraph.parser.python import PythonParser
from codegraph.parser.javascript import JavaScriptParser
from codegraph.parser.go import GoParser
from codegraph.parser.rust import RustParser
from codegraph.parser.java import JavaParser
from codegraph.parser.c_cpp import CCppParser


class TestPythonParser(unittest.TestCase):
    """Tests for the Python parser."""

    def setUp(self):
        self.parser = PythonParser()

    def test_parse_function(self):
        """Test extracting a simple function."""
        code = "def hello(name):\n    return 'Hello, ' + name\n"
        nodes = self.parser.parse("test.py", code)

        func_nodes = [n for n in nodes if n.node_type == NodeType.FUNCTION]
        self.assertEqual(len(func_nodes), 1)
        self.assertEqual(func_nodes[0].name, "hello")
        self.assertIn("name", func_nodes[0].signature)

    def test_parse_async_function(self):
        """Test extracting an async function."""
        code = "async def fetch_data(url):\n    pass\n"
        nodes = self.parser.parse("test.py", code)

        func_nodes = [n for n in nodes if n.node_type == NodeType.FUNCTION]
        self.assertEqual(len(func_nodes), 1)
        self.assertEqual(func_nodes[0].name, "fetch_data")
        self.assertTrue(func_nodes[0].metadata.get("is_async"))

    def test_parse_class(self):
        """Test extracting a class."""
        code = "class Animal:\n    def speak(self):\n        pass\n"
        nodes = self.parser.parse("test.py", code)

        class_nodes = [n for n in nodes if n.node_type == NodeType.CLASS]
        self.assertEqual(len(class_nodes), 1)
        self.assertEqual(class_nodes[0].name, "Animal")

    def test_parse_class_with_inheritance(self):
        """Test extracting a class with inheritance."""
        code = "class Dog(Animal):\n    pass\n"
        nodes = self.parser.parse("test.py", code)

        class_nodes = [n for n in nodes if n.node_type == NodeType.CLASS]
        self.assertEqual(len(class_nodes), 1)
        self.assertIn("Animal", class_nodes[0].metadata.get("bases", []))

    def test_parse_import(self):
        """Test extracting import statements."""
        code = "import os\nfrom sys import argv\n"
        nodes = self.parser.parse("test.py", code)

        import_nodes = [n for n in nodes if n.node_type == NodeType.IMPORT]
        self.assertEqual(len(import_nodes), 2)

    def test_parse_decorator(self):
        """Test extracting decorated functions."""
        code = "@staticmethod\ndef helper():\n    pass\n"
        nodes = self.parser.parse("test.py", code)

        func_nodes = [n for n in nodes if n.node_type == NodeType.FUNCTION]
        self.assertEqual(len(func_nodes), 1)
        self.assertIn("@staticmethod", func_nodes[0].signature)

    def test_parse_method(self):
        """Test that methods inside a class are detected."""
        code = "class MyClass:\n    def my_method(self):\n        pass\n"
        nodes = self.parser.parse("test.py", code)

        method_nodes = [n for n in nodes if n.node_type == NodeType.METHOD]
        self.assertEqual(len(method_nodes), 1)
        self.assertEqual(method_nodes[0].name, "my_method")

    def test_parse_constant(self):
        """Test extracting module-level constants."""
        code = "MAX_RETRIES = 3\n"
        nodes = self.parser.parse("test.py", code)

        const_nodes = [n for n in nodes if n.node_type == NodeType.CONSTANT]
        self.assertEqual(len(const_nodes), 1)
        self.assertEqual(const_nodes[0].name, "MAX_RETRIES")

    def test_parse_file_node(self):
        """Test that a file node is always created."""
        code = "# Just a comment\n"
        nodes = self.parser.parse("test.py", code)

        file_nodes = [n for n in nodes if n.node_type == NodeType.FILE]
        self.assertEqual(len(file_nodes), 1)

    def test_parse_return_type(self):
        """Test extracting function return type annotation."""
        code = "def add(a: int, b: int) -> int:\n    return a + b\n"
        nodes = self.parser.parse("test.py", code)

        func_nodes = [n for n in nodes if n.node_type == NodeType.FUNCTION]
        self.assertEqual(len(func_nodes), 1)
        self.assertEqual(func_nodes[0].metadata.get("return_type"), "int")


class TestJavaScriptParser(unittest.TestCase):
    """Tests for the JavaScript/TypeScript parser."""

    def setUp(self):
        self.parser = JavaScriptParser()

    def test_parse_function_declaration(self):
        """Test extracting a function declaration."""
        code = "function greet(name) {\n    return 'Hello ' + name;\n}\n"
        nodes = self.parser.parse("test.js", code)

        func_nodes = [n for n in nodes if n.node_type == NodeType.FUNCTION]
        self.assertEqual(len(func_nodes), 1)
        self.assertEqual(func_nodes[0].name, "greet")

    def test_parse_arrow_function(self):
        """Test extracting an arrow function."""
        code = "const double = (x) => x * 2;\n"
        nodes = self.parser.parse("test.js", code)

        func_nodes = [n for n in nodes if n.node_type == NodeType.FUNCTION]
        self.assertEqual(len(func_nodes), 1)
        self.assertEqual(func_nodes[0].name, "double")

    def test_parse_class(self):
        """Test extracting a class."""
        code = "class Person {\n    constructor(name) {\n        this.name = name;\n    }\n}\n"
        nodes = self.parser.parse("test.js", code)

        class_nodes = [n for n in nodes if n.node_type == NodeType.CLASS]
        self.assertEqual(len(class_nodes), 1)
        self.assertEqual(class_nodes[0].name, "Person")

    def test_parse_class_extends(self):
        """Test extracting a class with extends."""
        code = "class Dog extends Animal {\n}\n"
        nodes = self.parser.parse("test.js", code)

        class_nodes = [n for n in nodes if n.node_type == NodeType.CLASS]
        self.assertEqual(len(class_nodes), 1)
        self.assertEqual(class_nodes[0].metadata.get("extends"), "Animal")

    def test_parse_import(self):
        """Test extracting import statements."""
        code = "import React from 'react';\nimport { useState } from 'react';\n"
        nodes = self.parser.parse("test.js", code)

        import_nodes = [n for n in nodes if n.node_type == NodeType.IMPORT]
        self.assertEqual(len(import_nodes), 2)

    def test_parse_interface(self):
        """Test extracting TypeScript interface."""
        code = "interface User {\n    name: string;\n    age: number;\n}\n"
        nodes = self.parser.parse("test.ts", code)

        interface_nodes = [n for n in nodes if n.node_type == NodeType.INTERFACE]
        self.assertEqual(len(interface_nodes), 1)
        self.assertEqual(interface_nodes[0].name, "User")


class TestGoParser(unittest.TestCase):
    """Tests for the Go parser."""

    def setUp(self):
        self.parser = GoParser()

    def test_parse_package(self):
        """Test extracting package declaration."""
        code = "package main\n"
        nodes = self.parser.parse("main.go", code)

        pkg_nodes = [n for n in nodes if n.node_type == NodeType.PACKAGE]
        self.assertEqual(len(pkg_nodes), 1)
        self.assertEqual(pkg_nodes[0].name, "main")

    def test_parse_function(self):
        """Test extracting a function."""
        code = "func add(a int, b int) int {\n    return a + b\n}\n"
        nodes = self.parser.parse("main.go", code)

        func_nodes = [n for n in nodes if n.node_type == NodeType.FUNCTION]
        self.assertEqual(len(func_nodes), 1)
        self.assertEqual(func_nodes[0].name, "add")

    def test_parse_method(self):
        """Test extracting a method with receiver."""
        code = "func (c *Calculator) Add(a int, b int) int {\n    return a + b\n}\n"
        nodes = self.parser.parse("calc.go", code)

        method_nodes = [n for n in nodes if n.node_type == NodeType.METHOD]
        self.assertEqual(len(method_nodes), 1)
        self.assertEqual(method_nodes[0].name, "Add")

    def test_parse_struct(self):
        """Test extracting a struct."""
        code = "type Point struct {\n    X float64\n    Y float64\n}\n"
        nodes = self.parser.parse("geom.go", code)

        struct_nodes = [n for n in nodes if n.node_type == NodeType.STRUCT]
        self.assertEqual(len(struct_nodes), 1)
        self.assertEqual(struct_nodes[0].name, "Point")

    def test_parse_import(self):
        """Test extracting import statements."""
        code = 'import "fmt"\n'
        nodes = self.parser.parse("main.go", code)

        import_nodes = [n for n in nodes if n.node_type == NodeType.IMPORT]
        self.assertEqual(len(import_nodes), 1)


class TestRustParser(unittest.TestCase):
    """Tests for the Rust parser."""

    def setUp(self):
        self.parser = RustParser()

    def test_parse_function(self):
        """Test extracting a function."""
        code = "fn main() {\n    println!(\"Hello\");\n}\n"
        nodes = self.parser.parse("main.rs", code)

        func_nodes = [n for n in nodes if n.node_type == NodeType.FUNCTION]
        self.assertEqual(len(func_nodes), 1)
        self.assertEqual(func_nodes[0].name, "main")

    def test_parse_struct(self):
        """Test extracting a struct."""
        code = "struct Point {\n    x: f64,\n    y: f64,\n}\n"
        nodes = self.parser.parse("geom.rs", code)

        struct_nodes = [n for n in nodes if n.node_type == NodeType.STRUCT]
        self.assertEqual(len(struct_nodes), 1)
        self.assertEqual(struct_nodes[0].name, "Point")

    def test_parse_enum(self):
        """Test extracting an enum."""
        code = "enum Color {\n    Red,\n    Green,\n    Blue,\n}\n"
        nodes = self.parser.parse("color.rs", code)

        enum_nodes = [n for n in nodes if n.node_type == NodeType.ENUM]
        self.assertEqual(len(enum_nodes), 1)
        self.assertEqual(enum_nodes[0].name, "Color")

    def test_parse_trait(self):
        """Test extracting a trait."""
        code = "trait Drawable {\n    fn draw(&self);\n}\n"
        nodes = self.parser.parse("draw.rs", code)

        trait_nodes = [n for n in nodes if n.node_type == NodeType.TRAIT]
        self.assertEqual(len(trait_nodes), 1)
        self.assertEqual(trait_nodes[0].name, "Drawable")

    def test_parse_use(self):
        """Test extracting use statements."""
        code = "use std::collections::HashMap;\n"
        nodes = self.parser.parse("main.rs", code)

        import_nodes = [n for n in nodes if n.node_type == NodeType.IMPORT]
        self.assertEqual(len(import_nodes), 1)


class TestJavaParser(unittest.TestCase):
    """Tests for the Java parser."""

    def setUp(self):
        self.parser = JavaParser()

    def test_parse_class(self):
        """Test extracting a class."""
        code = "public class Hello {\n    public static void main(String[] args) {\n    }\n}\n"
        nodes = self.parser.parse("Hello.java", code)

        class_nodes = [n for n in nodes if n.node_type == NodeType.CLASS]
        self.assertEqual(len(class_nodes), 1)
        self.assertEqual(class_nodes[0].name, "Hello")

    def test_parse_interface(self):
        """Test extracting an interface."""
        code = "public interface Serializable {\n}\n"
        nodes = self.parser.parse("Serializable.java", code)

        interface_nodes = [n for n in nodes if n.node_type == NodeType.INTERFACE]
        self.assertEqual(len(interface_nodes), 1)
        self.assertEqual(interface_nodes[0].name, "Serializable")

    def test_parse_import(self):
        """Test extracting import statements."""
        code = "import java.util.List;\nimport java.util.ArrayList;\n"
        nodes = self.parser.parse("Main.java", code)

        import_nodes = [n for n in nodes if n.node_type == NodeType.IMPORT]
        self.assertEqual(len(import_nodes), 2)

    def test_parse_package(self):
        """Test extracting package declaration."""
        code = "package com.example;\n"
        nodes = self.parser.parse("Main.java", code)

        pkg_nodes = [n for n in nodes if n.node_type == NodeType.PACKAGE]
        self.assertEqual(len(pkg_nodes), 1)
        self.assertEqual(pkg_nodes[0].name, "com.example")

    def test_parse_method(self):
        """Test extracting methods."""
        code = "class Calc {\n    public int add(int a, int b) {\n        return a + b;\n    }\n}\n"
        nodes = self.parser.parse("Calc.java", code)

        method_nodes = [n for n in nodes if n.node_type == NodeType.METHOD]
        self.assertEqual(len(method_nodes), 1)
        self.assertEqual(method_nodes[0].name, "add")


class TestCCppParser(unittest.TestCase):
    """Tests for the C/C++ parser."""

    def setUp(self):
        self.parser = CCppParser()

    def test_parse_include(self):
        """Test extracting #include statements."""
        code = '#include <stdio.h>\n#include "myheader.h"\n'
        nodes = self.parser.parse("main.c", code)

        import_nodes = [n for n in nodes if n.node_type == NodeType.IMPORT]
        self.assertEqual(len(import_nodes), 2)

    def test_parse_function(self):
        """Test extracting a function."""
        code = "int add(int a, int b) {\n    return a + b;\n}\n"
        nodes = self.parser.parse("math.c", code)

        func_nodes = [n for n in nodes if n.node_type == NodeType.FUNCTION]
        self.assertEqual(len(func_nodes), 1)
        self.assertEqual(func_nodes[0].name, "add")

    def test_parse_struct(self):
        """Test extracting a struct."""
        code = "struct Point {\n    double x;\n    double y;\n};\n"
        nodes = self.parser.parse("geom.c", code)

        class_nodes = [n for n in nodes if n.node_type == NodeType.CLASS]
        self.assertEqual(len(class_nodes), 1)
        self.assertEqual(class_nodes[0].name, "Point")

    def test_parse_namespace(self):
        """Test extracting a namespace."""
        code = "namespace myapp {\n    int value = 42;\n}\n"
        nodes = self.parser.parse("main.cpp", code)

        ns_nodes = [n for n in nodes if n.node_type == NodeType.NAMESPACE]
        self.assertEqual(len(ns_nodes), 1)
        self.assertEqual(ns_nodes[0].name, "myapp")

    def test_parse_define(self):
        """Test extracting #define macros."""
        code = '#define MAX_SIZE 100\n'
        nodes = self.parser.parse("config.h", code)

        const_nodes = [n for n in nodes if n.node_type == NodeType.CONSTANT]
        self.assertEqual(len(const_nodes), 1)
        self.assertEqual(const_nodes[0].name, "MAX_SIZE")


if __name__ == "__main__":
    unittest.main()
