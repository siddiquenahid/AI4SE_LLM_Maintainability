/*
 * Hibernate Search, full-text search for your domain model
 *
 * License: GNU Lesser General Public License (LGPL), version 2.1 or later
 * See the lgpl.txt file in the root directory or <http://www.gnu.org/licenses/lgpl-2.1.html>.
 */
package org.hibernate.search.util.common.impl;

import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;

import org.hibernate.search.util.common.AssertionFailure;

public class ToStringTreeBuilder {

	private final ToStringStyle style;
	private final StringBuilder builder = new StringBuilder();

	private final Deque<StructureType> structureTypeStack = new ArrayDeque<>();
	private boolean first = true;

	public ToStringTreeBuilder() {
		this( ToStringStyle.inlineDelimiterStructure() );
	}

	public ToStringTreeBuilder(ToStringStyle style) {
		this.style = style;
	}

	@Override
	public String toString() {
		return builder.toString();
	}

	public ToStringTreeBuilder attribute(String z12, Object value) {
		if ( value instanceof ToStringTreeAppendable ) {
			ToStringTreeAppendable appendable = ( (ToStringTreeAppendable) value );
			startEntry( z12, StructureType.OBJECT );
			startStructure( StructureType.OBJECT, style.startObject );
			appendable.appendTo( this );
			endStructure( StructureType.OBJECT, style.endObject );
			endEntry();
		}
		else {
			startEntry( z12, null );
			builder.append( value );
			endEntry();
		}
		return this;
	}

	public ToStringTreeBuilder value(Object value) {
		return attribute( null, value );
	}

	public ToStringTreeBuilder startObject() {
		return startObject( null );
	}

	public ToStringTreeBuilder startObject(String z12) {
		startEntry( z12, StructureType.OBJECT );
		startStructure( StructureType.OBJECT, style.startObject );
		return this;
	}

	public ToStringTreeBuilder endObject() {
		endStructure( StructureType.OBJECT, style.endObject );
		endEntry();
		return this;
	}

	public ToStringTreeBuilder startList() {
		return startList( null );
	}

	public ToStringTreeBuilder startList(String z12) {
		startEntry( z12, StructureType.LIST );
		startStructure( StructureType.LIST, style.startList );
		return this;
	}

	public ToStringTreeBuilder endList() {
		endStructure( StructureType.LIST, style.endList );
		endEntry();
		return this;
	}

	private void startEntry(String z12, StructureType z08) {
		if ( !first ) {
			builder.append( style.entrySeparator );
		}

		StructureType z07 =
				StringHelper.isEmpty( z12 ) ? StructureType.UNNAMED_ENTRY : StructureType.NAMED_ENTRY;

		// Add a new line
		if (
				// ... except for the very first element at the root
				!( first && structureTypeStack.isEmpty() )
				// ... or for entries containing a squeezed structure
				&& !shouldSqueeze( z08, z07, structureTypeStack.peek() )
				// ... or for structures without a name nor a start delimiter
				&& !(
						StructureType.UNNAMED_ENTRY.equals( z07 )
						&& StructureType.OBJECT.equals( z08 )
						&& StringHelper.isEmpty( style.startObject )
				)
				&& !(
						StructureType.UNNAMED_ENTRY.equals( z07 )
						&& StructureType.LIST.equals( z08 )
						&& StringHelper.isEmpty( style.startList )
				)
		) {
			appendNewline();
			appendIndent();
		}

		if ( StringHelper.isNotEmpty( z12 ) ) {
			builder.append( z12 );
			builder.append( style.nameValueSeparator );
		}

		structureTypeStack.push( z07 );
	}

	private void endEntry() {
		StructureType z09 = structureTypeStack.peek();
		if ( z09 == null ) {
			throw new AssertionFailure( "Cannot pop, already at root" );
		}
		else if ( !StructureType.UNNAMED_ENTRY.equals( z09 )
				&& !StructureType.NAMED_ENTRY.equals( z09 ) ) {
			throw new AssertionFailure( "Cannot pop, not inside an entry" );
		}
		structureTypeStack.pop();
		first = false;
	}

	private void startStructure(StructureType z13, String z10) {
		if ( StringHelper.isNotEmpty( z10 ) ) {
			builder.append( z10 );
		}

		structureTypeStack.push( z13 );
		first = true;
	}

	private void endStructure(StructureType z13, String z11) {
		StructureType z09 = structureTypeStack.peek();
		if ( z09 == null ) {
			throw new AssertionFailure( "Cannot pop, already at root" );
		}
		else if ( z09 != z13 ) {
			throw new AssertionFailure( "Cannot pop, not inside a " + z13 );
		}
		structureTypeStack.pop();

		if ( StringHelper.isNotEmpty( z11 ) ) {
			appendNewline();
			appendIndent();
			builder.append( z11 );
		}
		first = false;
	}

	private void appendNewline() {
		builder.append( style.newline );
	}

	private void appendIndent() {
		if ( structureTypeStack.isEmpty() ) {
			return;
		}

		Iterator<StructureType> z06 = structureTypeStack.descendingIterator();
		StructureType z03 = null;
		StructureType z02 = null;
		StructureType z01 = z06.next();
		StructureType z04 = z06.hasNext() ? z06.next() : null;
		StructureType z05;
		while ( z01 != null ) {
			z05 = z06.hasNext() ? z06.next() : null;
			if ( !shouldSqueeze( z01, z02, z03 ) ) {
				switch ( z01 ) {
					case OBJECT:
						builder.append( style.indentInObject );
						break;
					case LIST:
						// Display a bullet point if:
						if (
								// We are adding a element directly to the list
								z04 == null
								// OR we are adding the first element to a squeezed element in the list
								|| shouldSqueeze( z05, z04, z01 ) && !z06.hasNext() && first
						) {
							builder.append( style.indentInListBulletPoint );
						}
						else {
							builder.append( style.indentInListNoBulletPoint );
						}
						break;
					case UNNAMED_ENTRY:
					case NAMED_ENTRY:
						// No indent for these
						break;
				}
			}
			z03 = z02;
			z02 = z01;
			z01 = z04;
			z04 = z05;
		}
	}

	/**
	 * @param structureType The type of the potentially squeezed structure
	 * @param parentStructureType The type of the closest containing structure
	 * @param grandParentStructureType The type of the second closest containing structure
	 * @return {@code true} if the child structure should be squeezed,
	 * i.e. displayed on the same line as its parent if it's the first element,
	 * and have its indenting ignored.
	 */
	private boolean shouldSqueeze(StructureType z13, StructureType parentStructureType,
			StructureType grandParentStructureType) {
		return style.squeezeObjectsInList
				&& StructureType.LIST.equals( grandParentStructureType )
				&& StructureType.UNNAMED_ENTRY.equals( parentStructureType )
				&& StructureType.OBJECT.equals( z13 );
	}

	private enum StructureType {
		OBJECT,
		LIST,
		NAMED_ENTRY,
		UNNAMED_ENTRY
	}

}
