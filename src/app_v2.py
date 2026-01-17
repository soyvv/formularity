"""
Formularity - Interactive Formula Management Web App (V2)

Multi-module tab-based interface with split layout.
"""

import json
import logging
import traceback
from pathlib import Path
from typing import Dict, Optional

from fastapi import Request
from fastapi.responses import JSONResponse
from nicegui import app, ui

from module_manager import ModuleManager, ModuleSession
from export import export_evaluations_to_csv
from formularity_dag import is_dataclass_type
from persistence import FormularityJSONEncoder
from enum import Enum

def is_enum_type(dtype) -> bool:
    """Check if a type is an Enum."""
    try:
        return dtype is not None and isinstance(dtype, type) and issubclass(dtype, Enum)
    except TypeError:
        return False

def get_enum_options(dtype) -> list:
    """Get the list of enum options as (value, name) pairs."""
    if is_enum_type(dtype):
        return [(member.value, member.name) for member in dtype]
    return []

# Initialize the module manager (max 5 modules)
manager = ModuleManager(max_modules=5)

# UI state
module_tabs: Dict[str, ui.tab] = {}
module_panels: Dict[str, ui.tab_panel] = {}

logger = logging.getLogger(__name__)


def create_header():
    """Create the top header with title and operations."""
    with ui.header().classes('items-center justify-between').style('padding: 0.5rem 1rem;'):
        ui.label('Formularity').classes('text-h4')

        with ui.row().classes('gap-2 items-center'):
            ui.button('Import Formula', on_click=show_import_dialog, icon='file_open')
            ui.button('Export', on_click=show_export_dialog, icon='download')

            # Show module count
            module_count = len(manager.get_all_module_names())
            ui.label(f'{module_count}/{manager.max_modules} modules').classes('text-body2')


async def show_import_dialog():
    """Show dialog to select and import a local formula file."""
    with ui.dialog() as dialog, ui.card():
        ui.label('Import Formula Module').classes('text-h6 mb-4')
        ui.label('Select a Python file containing formula definitions').classes('text-caption mb-4')

        file_path_state = {'path': None}
        file_label = ui.label('No file selected').classes('text-body2 text-grey-6')

        async def pick_file():
            """Open native file picker to select a Python file."""
            try:
                # Use NiceGUI's native file picker for local files
                result = await app.native.main_window.create_file_dialog(
                    allow_multiple=False,
                    file_types=('Python files (*.py)',)
                )
                if result and len(result) > 0:
                    file_path_state['path'] = Path(result[0])
                    file_label.set_text(f'Selected: {file_path_state["path"].name}')
                    ui.notify(f'Selected: {file_path_state["path"].name}', type='info')
            except Exception as error:
                traceback.print_exc()
                ui.notify(f'File picker error: {str(error)}', type='negative')

        def do_import():
            """Import the selected file."""
            try:
                if file_path_state['path'] is None:
                    ui.notify('Please select a file first', type='warning')
                    return

                file_path = file_path_state['path']
                if not file_path.exists():
                    ui.notify(f'File not found: {file_path}', type='negative')
                    return

                load_result = manager.load_module(file_path)

                ui.notify(
                    f"Loaded {load_result['module_name']} with {load_result['node_count']} nodes",
                    type='positive'
                )

                dialog.close()
                # Refresh UI to show new tab
                ui.navigate.reload()

            except Exception as error:
                ui.notify(f'Import error: {str(error)}', type='negative')

        # File picker button
        ui.button('Browse...', on_click=pick_file, icon='folder_open').classes('w-full')

        with ui.row().classes('gap-2 mt-4'):
            ui.button('Import', on_click=do_import, color='primary')
            ui.button('Cancel', on_click=dialog.close)

    dialog.open()


def show_export_dialog():
    """Show dialog to select and export evaluations."""
    with ui.dialog() as dialog, ui.card().classes('w-96'):
        ui.label('Export Evaluations').classes('text-h6')

        evaluations = manager.get_all_evaluations()

        if not evaluations:
            ui.label('No evaluations saved yet.')
            ui.button('Close', on_click=dialog.close)
            dialog.open()
            return

        ui.label(f'{len(evaluations)} evaluations available:')

        columns = [
            {'name': 'select', 'label': '✓', 'field': 'select', 'align': 'left'},
            {'name': 'id', 'label': 'ID', 'field': 'id', 'sortable': True},
            {'name': 'timestamp', 'label': 'Time', 'field': 'timestamp', 'sortable': True},
            {'name': 'formula', 'label': 'Formula', 'field': 'formula'},
        ]

        rows = [
            {
                'id': e.id[:8] + '...',
                'timestamp': e.timestamp[:19],
                'formula': e.formula_module_name,
                'full_id': e.id
            }
            for e in evaluations
        ]

        table = ui.table(columns=columns, rows=rows, row_key='full_id')
        table.add_slot('body-cell-select', '''
            <q-td :props="props">
                <q-checkbox v-model="props.row.selected" />
            </q-td>
        ''')

        for row in table.rows:
            row['selected'] = False

        async def do_export():
            selected_ids = [row['full_id'] for row in table.rows if row.get('selected')]

            if not selected_ids:
                ui.notify('No evaluations selected', type='warning')
                return

            try:
                output_path = Path.cwd() / 'exports' / f'evaluations_export.csv'
                export_evaluations_to_csv(manager.store, selected_ids, output_path)
                ui.notify(f'Exported {len(selected_ids)} evaluations to {output_path}', type='positive')
                dialog.close()
            except Exception as e:
                ui.notify(f'Export error: {str(e)}', type='negative')

        with ui.row():
            ui.button('Export Selected', on_click=do_export, color='primary')
            ui.button('Cancel', on_click=dialog.close)

    dialog.open()


def create_module_content(module_name: str):
    """Create the content for a module tab (split layout)."""
    session = manager.get_session(module_name)
    if session is None:
        ui.label('Module not found')
        return

    # Split layout: left panel (15%) + right graph (85%)
    with ui.splitter(value=15).classes('w-full h-full') as splitter:
        with splitter.before:
            create_left_panel(module_name, session)

        with splitter.after:
            create_graph_panel(module_name, session)


def create_left_panel(module_name: str, session: ModuleSession):
    """Create the left panel with Input/Context/Evaluate tabs."""
    with ui.card().classes('w-full h-full'):
        with ui.tabs().classes('w-full') as tabs:
            input_tab = ui.tab('Inputs', icon='input').props('dense')
            context_tab = ui.tab('Context', icon='settings').props('dense')
            evaluate_tab = ui.tab('Evaluate', icon='play_arrow').props('dense')

        with ui.tab_panels(tabs, value=input_tab).classes('w-full'):
            with ui.tab_panel(input_tab):
                create_inputs_content(module_name, session)

            with ui.tab_panel(context_tab):
                create_context_content(module_name, session)

            with ui.tab_panel(evaluate_tab):
                create_evaluate_content(module_name, session)


def create_inputs_content(module_name: str, session: ModuleSession):
    """Create the inputs panel content."""
    input_nodes = []
    for node in session.graph.nodes.values():
        from formularity_dag import InputNode, ContextNode
        if isinstance(node, InputNode) and not isinstance(node, ContextNode):
            input_nodes.append({
                'name': node.name,
                'dtype': node.dtype.__name__ if node.dtype else 'any',
                'dtype_class': node.dtype,  # Keep original type for enum detection
                'description': node.description,
                'value': session.input_values.get(node.name),
                'is_dataclass': is_dataclass_type(node.dtype) if node.dtype else False,
                'is_enum': is_enum_type(node.dtype) if node.dtype else False,
                'enum_options': get_enum_options(node.dtype) if node.dtype else [],
                'is_required': node.is_required,
            })

    if not input_nodes:
        ui.label('No inputs defined.').classes('text-body2 text-grey-6')
        return

    with ui.column().classes('w-full gap-2').style('padding: 0.25rem;'):
        for node_info in input_nodes:
            create_input_widget(module_name, session, node_info)


def create_context_content(module_name: str, session: ModuleSession):
    """Create the context panel content."""
    context_nodes = []
    for node in session.graph.nodes.values():
        from formularity_dag import ContextNode
        if isinstance(node, ContextNode):
            context_nodes.append({
                'name': node.name,
                'dtype': node.dtype.__name__ if node.dtype else 'any',
                'dtype_class': node.dtype,  # Keep original type for enum detection
                'description': node.description,
                'value': session.context_values.get(node.name),
                'is_dataclass': is_dataclass_type(node.dtype) if node.dtype else False,
                'is_enum': is_enum_type(node.dtype) if node.dtype else False,
                'enum_options': get_enum_options(node.dtype) if node.dtype else [],
                'is_required': node.is_required,
            })

    if not context_nodes:
        ui.label('No context parameters defined.').classes('text-body2 text-grey-6')
        return

    with ui.column().classes('w-full gap-2').style('padding: 0.25rem;'):
        for node_info in context_nodes:
            create_input_widget(module_name, session, node_info)


def create_evaluate_content(module_name: str, session: ModuleSession):
    """Create the evaluate panel content."""
    ui.label('Evaluation').classes('text-h6 mb-4')

    # Store results container reference for later use
    results_container_ref = {'container': None}

    # Evaluate button
    with ui.row().classes('gap-2 mb-4'):
        ui.button('Evaluate', on_click=lambda: evaluate_graph(module_name, results_container_ref['container']), icon='play_arrow', color='primary')
        ui.button('Save Result', on_click=lambda: save_evaluation(module_name), icon='save').props('outline')

    # Results panel
    ui.separator().classes('my-4')
    ui.label('Results').classes('text-h6 mb-2')

    # Results container (created in correct visual order)
    results_container = ui.column().classes('w-full')
    results_container_ref['container'] = results_container

    # Show initial results if available
    if session.last_result:
        with results_container:
            display_results(session.last_result)
    else:
        with results_container:
            ui.label('No evaluation results yet. Click "Evaluate" to run.').classes('text-caption')


def evaluate_graph(module_name: str, results_container):
    """Evaluate the compute graph for a module."""
    session = manager.get_session(module_name)
    if session is None:
        ui.notify('Module not found', type='negative')
        return

    try:
        if not session.is_ready_to_evaluate():
            ui.notify('Graph not ready. Ensure all inputs are set.', type='warning')
            return

        session.evaluate()
        ui.notify('Evaluation successful!', type='positive')

        # Clear and update results container dynamically
        results_container.clear()
        with results_container:
            display_results(session.last_result)

        # Update the cached graph data with new evaluation results
        if session.last_result:
            all_values = session.last_result['all_values']
            # Convert dataclass and enum values for JSON serialization
            from dataclasses import is_dataclass
            from formularity_dag import dataclass_to_dict

            serializable_values = {}
            for node_name, value in all_values.items():
                if is_dataclass(value):
                    serializable_values[node_name] = dataclass_to_dict(value)
                elif isinstance(value, Enum):
                    serializable_values[node_name] = value.value
                else:
                    serializable_values[node_name] = value

            # Emit values:updated event to update the graph via event bus
            payload = json.dumps({'module_name': module_name, 'values': serializable_values}, cls=FormularityJSONEncoder)
            ui.run_javascript(f'window.FormularityBus?.emit("values:updated", {payload});')

    except Exception as e:
        ui.notify(f'Evaluation error: {str(e)}', type='negative')


def save_evaluation(module_name: str):
    """Save the current evaluation for a module."""
    try:
        eval_id = manager.save_evaluation(module_name)
        ui.notify(f'Evaluation saved: {eval_id[:8]}...', type='positive')
    except Exception as e:
        ui.notify(f'Error saving evaluation: {str(e)}', type='negative')


def display_results(result: dict):
    """Display evaluation results."""
    ui.label(f"Evaluated at: {result['timestamp']}").classes('text-caption mb-2')

    # Outputs
    if result['outputs']:
        with ui.expansion('Outputs ⭐', value=True).classes('w-full'):
            for name, value in result['outputs'].items():
                ui.label(f"{name} = {value}").classes('font-mono text-sm')

    # State nodes
    if result['state']:
        with ui.expansion('State Nodes', value=False).classes('w-full'):
            for name, value in result['state'].items():
                if name not in result['outputs']:
                    ui.label(f"{name} = {value}").classes('font-mono text-sm')

    # Inputs
    if result['inputs']:
        with ui.expansion('Inputs', value=False).classes('w-full'):
            for name, value in result['inputs'].items():
                ui.label(f"{name} = {value}").classes('font-mono text-sm')

    # Context
    if result['context']:
        with ui.expansion('Context', value=False).classes('w-full'):
            for name, value in result['context'].items():
                ui.label(f"{name} = {value}").classes('font-mono text-sm')


def create_input_widget(module_name: str, session: ModuleSession, node_info: dict):
    """Create an input widget for a node."""
    name = node_info['name']
    dtype = node_info['dtype']
    dtype_class = node_info.get('dtype_class')
    description = node_info['description']
    value = node_info['value']
    is_dataclass = node_info.get('is_dataclass', False)
    is_enum = node_info.get('is_enum', False)
    enum_options = node_info.get('enum_options', [])
    is_required = node_info.get('is_required', True)

    # Check if this is a simple single-line type (including enums)
    is_simple_type = dtype in ('int', 'float', 'str', 'bool') or is_enum

    with ui.card().classes('w-full').style('padding: 0.5rem; box-shadow: 0 1px 2px rgba(0,0,0,0.08);'):
        if is_simple_type:
            # For simple types: name, type, and input on same line
            with ui.row().classes('items-center gap-2 w-full'):
                label = ui.label(name).classes('font-bold text-sm').style('min-width: 80px;')
                if description:
                    label.tooltip(description)
                ui.badge(dtype, color='blue-grey').props('outline dense').classes('text-xs')
                if not is_required:
                    ui.badge('optional', color='grey').props('outline dense').classes('text-xs')

                # Input widget
                if is_enum:
                    # Enum: render as dropdown
                    # Get current value - could be enum instance or raw value
                    current_value = value.value if isinstance(value, Enum) else value

                    def on_enum_change(e, node_name=name, enum_class=dtype_class):
                        # Convert selected value back to enum
                        if enum_class and e.value is not None:
                            for member in enum_class:
                                if member.value == e.value:
                                    session.set_input_value(node_name, member)
                                    break

                    ui.select(
                        options={opt[0]: opt[1] for opt in enum_options},
                        value=current_value,
                        on_change=on_enum_change
                    ).classes('flex-grow').props('outlined dense')
                elif dtype == 'int':
                    ui.number(
                        value=value,
                        on_change=lambda e: session.set_input_value(name, int(e.value or 0))
                    ).classes('flex-grow').props('outlined dense hide-bottom-space')
                elif dtype == 'float':
                    ui.number(
                        value=value,
                        on_change=lambda e: session.set_input_value(name, float(e.value or 0.0))
                    ).classes('flex-grow').props('outlined dense hide-bottom-space')
                elif dtype == 'str':
                    ui.input(
                        value=value,
                        on_change=lambda e: session.set_input_value(name, e.value)
                    ).classes('flex-grow').props('outlined dense hide-bottom-space')
                elif dtype == 'bool':
                    ui.checkbox(
                        text='',
                        value=value,
                        on_change=lambda e: session.set_input_value(name, e.value)
                    )
        else:
            # For complex types: name/type on top, input below
            with ui.row().classes('items-center gap-2 mb-1'):
                label = ui.label(name).classes('font-bold text-sm')
                if description:
                    label.tooltip(description)
                ui.badge(dtype, color='blue-grey').props('outline dense').classes('text-xs')
                if not is_required:
                    ui.badge('optional', color='grey').props('outline dense').classes('text-xs')

            # Input widget
            if is_dataclass:
                # Serialize dataclass instance to dict if needed
                from formularity_dag import dataclass_to_dict
                from dataclasses import is_dataclass
                if is_dataclass(value):
                    value = dataclass_to_dict(value)

                def on_json_change(e, node_name=name):
                    try:
                        session.set_input_value(node_name, e.content['json'])
                    except (KeyError, TypeError):
                        pass

                ui.json_editor({'content': {'json': value}}, on_change=on_json_change).classes('w-full').style('max-height: 300px;')
            elif dtype == 'list':
                def on_list_change(e, node_name=name):
                    try:
                        session.set_input_value(node_name, e.content['json'])
                    except (KeyError, TypeError):
                        pass

                ui.json_editor({'content': {'json': value or []}}, on_change=on_list_change).classes('w-full').style('max-height: 200px;')
            elif dtype == 'dict':
                def on_dict_change(e, node_name=name):
                    try:
                        session.set_input_value(node_name, e.content['json'])
                    except (KeyError, TypeError):
                        pass

                ui.json_editor({'content': {'json': value or {}}}, on_change=on_dict_change).classes('w-full').style('max-height: 200px;')
            else:
                ui.input(
                    value=str(value),
                    on_change=lambda e: session.set_input_value(name, e.value)
                ).classes('w-full').props('outlined dense hide-bottom-space')


def create_graph_panel(module_name: str, session: ModuleSession):
    """Create the graph visualization panel."""
    with ui.card().classes('w-full h-full'):
        # Add close button for this module
        with ui.row().classes('items-center justify-between w-full mb-2'):
            ui.label(f'Graph: {module_name}').classes('text-h6')
            ui.button('Reload', on_click=lambda: reload_module(module_name), icon='refresh').props('flat dense')
            ui.button('Close', on_click=lambda: close_module(module_name), icon='close').props('flat dense')

        # Create container for graph
        graph_container = ui.element('div').classes('w-full').style('height: calc(100vh - 250px); min-height: 500px; border: 1px solid #ccc; border-radius: 8px;')
        graph_container.props(f'id="graph-{module_name}"')
        # Graph rendering is handled client-side (graph_viz_v2.js) on tab activation.


def reload_module(module_name: str):
    """Reload a module."""
    try:
        result = manager.reload_module(module_name)
        ui.notify(f"Reloaded {result['module_name']}", type='positive')
        ui.navigate.reload()
    except Exception as e:
        ui.notify(f'Error reloading module: {str(e)}', type='negative')


def close_module(module_name: str):
    """Close a module."""
    try:
        success = manager.close_module(module_name)
        if success:
            ui.notify(f"Closed {module_name}", type='positive')
            ui.navigate.reload()
        else:
            ui.notify(f"Module {module_name} not found", type='warning')
    except Exception as e:
        ui.notify(f'Error closing module: {str(e)}', type='negative')


# REST API endpoints
@app.post('/api/layout/save')
async def api_save_layout(request: Request):
    """
    REST API: Save graph layout for a module.

    Request body:
    {
        "module_name": "sample_formula",
        "layout": [
            {
                "node_name": "some_node",
                "position_data": {"x": 113, "y": 313}
            },
            {
                "node_name": "input_node",
                "position_data": {"input_idx": 2}
            },
            {
                "node_name": "output_node",
                "position_data": {"output_idx": 3}
            }
        ]
    }

    Response:
    {
        "success": true,
        "message": "Layout saved successfully",
        "module_path": "/absolute/path/to/module.py"
    }
    """
    try:
        data = await request.json()
        module_name = data.get('module_name')
        layout = data.get('layout')

        if not module_name or not layout:
            return {
                'success': False,
                'error': 'Missing required fields: module_name and layout'
            }, 400

        # Validate layout structure
        if not isinstance(layout, list):
            return {
                'success': False,
                'error': 'Layout must be a list of node position data'
            }, 400

        for item in layout:
            if 'node_name' not in item or 'position_data' not in item:
                return {
                    'success': False,
                    'error': 'Each layout item must have node_name and position_data'
                }, 400

        # Save layout
        manager.save_layout(module_name, layout)

        # Get module path for confirmation
        session = manager.get_session(module_name)
        module_path = str(session.module_path.absolute()) if session else None

        return {
            'success': True,
            'message': 'Layout saved successfully',
            'module_path': module_path
        }

    except RuntimeError as e:
        traceback.print_exc()
        return {
            'success': False,
            'error': str(e)
        }, 404
    except Exception as e:
        traceback.print_exc()
        return {
            'success': False,
            'error': f'Internal server error: {str(e)}'
        }, 500


@app.post('/api/layout/get')
async def api_get_layout(request: Request):
    """
    REST API: Get saved layout for a module.

    Request body:
    {
        "module_name": "sample_formula"
    }

    Response:
    {
        "success": true,
        "layout": {
            "module_path": "/absolute/path/to/module.py",
            "layout": [...]
        }
    }
    """
    try:
        data = await request.json()
        module_name = data.get('module_name')

        if not module_name:
            return {
                'success': False,
                'error': 'Missing required field: module_name'
            }, 400

        layout = manager.get_layout(module_name)

        if layout is None:
            return {
                'success': False,
                'error': 'No saved layout found for this module'
            }, 404

        return {
            'success': True,
            'layout': layout
        }

    except Exception as e:
        traceback.print_exc()
        return {
            'success': False,
            'error': f'Internal server error: {str(e)}'
        }, 500


@app.post('/api/layout/delete')
async def api_delete_layout(request: Request):
    """
    REST API: Delete saved layout for a module.

    Request body:
    {
        "module_name": "sample_formula"
    }

    Response:
    {
        "success": true,
        "message": "Layout deleted successfully"
    }
    """
    try:
        data = await request.json()
        module_name = data.get('module_name')

        if not module_name:
            return {
                'success': False,
                'error': 'Missing required field: module_name'
            }, 400

        deleted = manager.delete_layout(module_name)

        if not deleted:
            return {
                'success': False,
                'error': 'No saved layout found for this module'
            }, 404

        return {
            'success': True,
            'message': 'Layout deleted successfully'
        }

    except Exception as e:
        traceback.print_exc()
        return {
            'success': False,
            'error': f'Internal server error: {str(e)}'
        }, 500


@app.post('/api/graph/get')
async def api_get_graph(request: Request):
    """REST API: Get graph metadata (nodes/edges/values) for a module."""
    try:
        data = await request.json()
        module_name = data.get('module_name')
        if not module_name:
            return JSONResponse({'success': False, 'error': 'Missing required field: module_name'}, status_code=400)

        session = manager.get_session(module_name)
        if session is None:
            return JSONResponse({'success': False, 'error': f'Module not found: {module_name}'}, status_code=404)

        metadata = session.graph.get_node_metadata()
        metadata['module_name'] = module_name

        if session.last_result:
            all_values = session.last_result['all_values']
            from dataclasses import is_dataclass
            from formularity_dag import dataclass_to_dict
            for node in metadata.get('nodes', []):
                node_name = node.get('name')
                if node_name in all_values:
                    value = all_values[node_name]
                    if is_dataclass(value):
                        value = dataclass_to_dict(value)
                    elif isinstance(value, Enum):
                        value = value.value
                    node['value'] = value

        return {'success': True, 'graph': metadata}

    except Exception as e:
        traceback.print_exc()
        return JSONResponse({'success': False, 'error': f'Internal server error: {str(e)}'}, status_code=500)


@app.post('/api/event/emit')
async def api_event_emit(request: Request):
    """REST API: Receive client-side events (from graph_viz_v2)."""
    try:
        data = await request.json()
        event_name = data.get('event')
        payload = data.get('payload')

        if not event_name:
            return JSONResponse({'success': False, 'error': 'Missing required field: event'}, status_code=400)

        # Hook point for future server-side reactions.
        logger.info('client_event=%s payload=%s', event_name, payload)

        return {'success': True}

    except Exception as e:
        traceback.print_exc()
        return JSONResponse({'success': False, 'error': f'Internal server error: {str(e)}'}, status_code=500)


# Main UI layout
@ui.page('/')
def main_page():
    """Main application page."""
    create_header()

    module_names = manager.get_all_module_names()

    if not module_names:
        with ui.card().classes('w-full text-center p-8'):
            ui.label('No modules loaded').classes('text-h5 mb-4')
            ui.label('Click "Import Module" to load a formula file').classes('text-body1')
        return

    # Determine which module to show (use active module if available, otherwise first)
    active_module = manager.active_module if manager.active_module in module_names else module_names[0]

    # Add D3.js + d3-dag (UMD build) + graph viz (V2) once per page.
    ui.add_head_html('<script src="https://d3js.org/d3.v7.min.js"></script>')
    ui.add_head_html('<script src="https://unpkg.com/d3-dag@0.12.0/dist/d3-dag.min.js"></script>')
    import time
    cache_buster = int(time.time() * 1000)
    ui.add_head_html(f'<script src="/static/graph_viz_v2.js?v={cache_buster}"></script>')

    # Create module tabs (left-aligned with adaptive width)
    with ui.tabs().props('align=left').classes('w-full') as tabs:
        for module_name in module_names:
            # Adaptive width with max cap at 200px, no icon for compact horizontal layout
            module_tabs[module_name] = (
                ui.tab(module_name)
                .props(f'dense no-caps name={module_name}')
                .style('max-width: 200px; min-width: 80px;')
            )

    # Function to handle tab changes
    def on_tab_change(e):
        # e.value is the tab "name" (module_name) because we set `name=...` on each tab.
        module_name = e.value
        if module_name in module_tabs:
            payload = json.dumps({'module_name': module_name})
            ui.run_javascript(f'window.FormularityBus?.emit("tab:changed", {payload});')

    # Create module tab panels - default to active module
    with ui.tab_panels(tabs, value=active_module, on_change=on_tab_change).classes('w-full').style('height: calc(100vh - 120px)'):
        for module_name in module_names:
            with ui.tab_panel(module_name):
                create_module_content(module_name)

    # Initial render for the active module (client-side graph_viz_v2 listens for this event).
    initial_payload = json.dumps({'module_name': active_module})
    ui.run_javascript(f'setTimeout(() => window.FormularityBus?.emit("tab:changed", {initial_payload}), 50);')


# Configure app
app.add_static_files('/static', str(Path(__file__).parent / 'static'))


if __name__ in {'__main__', '__mp_main__'}:
    # Auto-load sample formula if it exists
    sample_path = Path(__file__).parent / 'sample_grid_formula.py'
    if sample_path.exists():
        try:
            manager.load_module(sample_path)
            print(f"Auto-loaded sample formula: {sample_path}")
        except Exception as e:
            print(f"Could not auto-load sample formula: {e}")

    # Maximize window on startup
    app.native.window_args['maximized'] = True

    ui.run(
        title='Formularity',
        native=True,  # Enable native desktop mode for local file access
        window_size=(1400, 900),  # Fallback size if maximized fails
        reload=False,
    )
