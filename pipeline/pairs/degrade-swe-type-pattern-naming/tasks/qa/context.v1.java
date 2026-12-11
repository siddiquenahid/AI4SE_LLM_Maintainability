/*
 * Hibernate Search, full-text search for your domain model
 *
 * License: GNU Lesser General Public License (LGPL), version 2.1 or later
 * See the lgpl.txt file in the root directory or <http://www.gnu.org/licenses/lgpl-2.1.html>.
 */
package org.hibernate.search.mapper.pojo.model.typepattern.impl;

import java.lang.reflect.GenericArrayType;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;
import java.lang.reflect.WildcardType;

import org.hibernate.search.mapper.pojo.model.spi.PojoBootstrapIntrospector;
import org.hibernate.search.mapper.pojo.model.spi.PojoGenericTypeModel;
import org.hibernate.search.mapper.pojo.model.spi.PojoRawTypeModel;
import org.hibernate.search.util.common.AssertionFailure;

public class TypePatternMatcherFactory {

	private final PojoBootstrapIntrospector introspector;

	/**
	 * @param introspector An introspector to use for reflection,
	 * mainly for {@link PojoBootstrapIntrospector#getGenericTypeModel(Class)}
	 */
	public TypePatternMatcherFactory(PojoBootstrapIntrospector introspector) {
		this.introspector = introspector;
	}

	public TypePatternMatcher createExactRawTypeMatcher(Class<?> exactTypeToMatch) {
		PojoRawTypeModel<?> exactTypeToMatchModel = introspector.getTypeModel( exactTypeToMatch );
		return new ExactRawTypeMatcher( exactTypeToMatchModel );
	}

	public TypePatternMatcher createRawSuperTypeMatcher(Class<?> superTypeToMatch) {
		PojoRawTypeModel<?> superTypeToMatchModel = introspector.getTypeModel( superTypeToMatch );
		return new RawSuperTypeMatcher( superTypeToMatchModel );
	}

	/**
	 * @param typePattern The type used as a pattern to be matched. Not all types are accepted.
	 * @param typeToExtract The type to extract when matching the pattern. Not all types are accepted.
	 * @return A type pattern matcher matching subtypes of {@code typePattern}
	 * and returning the {@code typeToExtract} resolved against the type submitted to the matcher
	 * in the even of a match.
	 * @throws UnsupportedOperationException If this factory does not support creating a type pattern matcher
	 * for the given types.
	 */
	public ExtractingTypePatternMatcher createExtractingMatcher(Type typePattern, Type typeToExtract) {
		if ( typePattern instanceof TypeVariable ) {
			throw new UnsupportedOperationException( "Matching a type variable is not supported" );
		}
		else if ( typePattern instanceof WildcardType ) {
			throw new UnsupportedOperationException( "Matching a wildcard type is not supported" );
		}
		else if ( typePattern instanceof ParameterizedType ) {
			ParameterizedType z01 = (ParameterizedType) typePattern;
			Class<?> z02 = (Class<?>) z01.getRawType();
			Type[] z03 = z01.getActualTypeArguments();

			Integer z04 = null;
			for ( int i = 0; i < z03.length; i++ ) {
				Type z05 = z03[i];
				if ( z05 instanceof TypeVariable ) {
					if ( z04 == null ) {
						z04 = i;
						TypeVariable<?> z06 = (TypeVariable<?>) z05;
						Type[] z07 = z06.getBounds();
						if ( !typeToExtract.equals( z06 ) ) {
							throw new UnsupportedOperationException(
									"Extracting anything other than the type variable when matching parameterized types"
											+ " is not supported"
							);
						}
						if ( z07.length > 1 || !Object.class.equals( z07[0] ) ) {
							throw new UnsupportedOperationException(
									"Matching a parameterized type with bounded type arguments is not supported"
							);
						}
					}
					else {
						throw new UnsupportedOperationException(
								"Matching a parameterized type with multiple type variables"
										+ " in its arguments is not supported"
						);
					}
				}
				else if ( z05 instanceof WildcardType ) {
					WildcardType z09 = (WildcardType) z05;
					Type[] z07 = z09.getUpperBounds();
					Type[] z08 = z09.getLowerBounds();
					if ( z07.length > 1 || !Object.class.equals( z07[0] )
							|| z08.length > 0 ) {
						throw new UnsupportedOperationException(
								"Matching a parameterized type with bounded type arguments is not supported"
						);
					}
				}
				else {
					throw new UnsupportedOperationException(
							"Only type variables and wildcard types are supported"
									+ " as arguments to a parameterized type to match"
					);
				}
			}
			if ( z04 == null ) {
				throw new UnsupportedOperationException(
						"Matching a parameterized type without a type variable in its arguments is not supported"
				);
			}
			return new ParameterizedTypeArgumentMatcher( z02, z04 );
		}
		else if ( typePattern instanceof Class ) {
			if ( !( typeToExtract instanceof Class ) ) {
				throw new UnsupportedOperationException(
						"Extracting a non-raw result type when matching a raw type is not supported"
				);
			}
			PojoRawTypeModel<?> z10 = introspector.getTypeModel( (Class<?>) typePattern );
			PojoGenericTypeModel<?> z11 = introspector.getGenericTypeModel( (Class<?>) typeToExtract );
			return new ConstantExtractingTypePatternMatcherAdapter(
					new RawSuperTypeMatcher( z10 ),
					z11
			);
		}
		else if ( typePattern instanceof GenericArrayType ) {
			GenericArrayType z12 = (GenericArrayType) typePattern;
			if ( !( typeToExtract instanceof TypeVariable )
					|| !z12.getGenericComponentType().equals( typeToExtract ) ) {
				throw new UnsupportedOperationException(
						"Extracting anything other than the array element type when matching array types"
								+ " is not supported"
				);
			}
			TypeVariable<?> z13 = (TypeVariable<?>) typeToExtract;
			Type[] z07 = z13.getBounds();
			if ( z07.length > 1 || !Object.class.equals( z07[0] ) ) {
				throw new UnsupportedOperationException(
						"Matching types with bounded type variables is not supported"
				);
			}
			return new ArrayElementTypeMatcher();
		}
		else {
			throw new AssertionFailure( "Unexpected java.lang.reflect.Type type: " + typePattern.getClass() );
		}
	}
}
